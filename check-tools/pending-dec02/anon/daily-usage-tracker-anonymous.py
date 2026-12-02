import json
import boto3
import hashlib
from datetime import datetime, timezone

# Anonymous limit abuse protection (added Sep 2026 after a scraper burst from ~130 cloud IPs).
# The page allows 1 anonymous analysis per day and stops when usage >= 1, so blocked
# requests are answered with usage = BLOCKED_USAGE.
BLOCKED_USAGE = 1
# Cloud hosting ranges that sent automated traffic (Alibaba Cloud 47.82.x, Tencent Cloud 43.119.x).
# Real visitors don't browse from cloud servers.
BLOCKED_IP_PREFIXES = ('47.82.', '43.119.')
# Max anonymous analyses per /24 network (IPv4) or /64 (IPv6) per day, to catch bots rotating
# through neighbouring addresses. Households and offices share one IP, so this rarely affects people.
SUBNET_DAILY_LIMIT = 5
# A ceiling for the whole site (2 Dec 2026). From 25 Nov a scripted browser ran the analysis page through a pool of home-internet
# addresses (a "residential proxy" network): 44 analyses in one minute on 28 Nov, 166 and 179 a day on 26 and 27 Nov, each a
# different address and a different stock, so no address or network limit can tell them from people. Real anonymous use was 1 to
# 13 analyses a day. So: at most ANON_WINDOW_LIMIT free analyses in any ANON_WINDOW_MIN minutes, and ANON_DAY_LIMIT a day, for
# everyone not signed in together; past it the page offers the free trial (signed-in visitors are not affected).
ANON_WINDOW_MIN, ANON_WINDOW_LIMIT, ANON_DAY_LIMIT = 10, 8, 40
_CACHE = {}          # counts read in the last few seconds, kept in the warm function so a burst adds no reads


def site_counts(table, date, now):
    """(analyses in this window, analyses today) for every anonymous visitor together; cached 15 seconds."""
    hit = _CACHE.get('c')
    if hit and (now - hit[0]).total_seconds() < 15:
        return hit[1]
    win, day = window_key(date, now), f"anonday@{date}"
    try:
        got = table.meta.client.batch_get_item(RequestItems={table.name: {'Keys': [{'user_date': win}, {'user_date': day}]}})
        items = {i['user_date']: int(i.get('usage_count', 0)) for i in got['Responses'].get(table.name, [])}
        counts = (items.get(win, 0), items.get(day, 0))
    except Exception as e:
        print(f"site counts not read: {e}")
        counts = (0, 0)
    _CACHE['c'] = (now, counts)
    return counts


def window_key(date, now):
    return f"anonwin@{date}T{now.hour:02d}:{now.minute // ANON_WINDOW_MIN * ANON_WINDOW_MIN:02d}"   # "@": out of the daily email


def get_client_ip(event, body):
    """Prefer the real source IP from the Function URL request; fall back to what the browser sent."""
    source_ip = (event.get('requestContext') or {}).get('http', {}).get('sourceIp')
    return source_ip or body.get('ip_address')


def get_subnet(ip_address):
    if ':' in ip_address:
        return ':'.join(ip_address.split(':')[:4])
    return '.'.join(ip_address.split('.')[:3])


def is_blocked_ip(ip_address):
    return ip_address.startswith(BLOCKED_IP_PREFIXES)


def blocked_response(reason, ip_address):
    print(f"🚫 Anonymous usage blocked ({reason}) for IP: {ip_address}")
    return {
        'statusCode': 200,
        'body': json.dumps({'usage': BLOCKED_USAGE, 'blocked': True})
    }


def is_bot(user_agent, ip_address):
    """Detect if request is from a bot/crawler"""
    if not user_agent:
        return False

    # Known bot patterns
    bot_patterns = ['bot', 'crawler', 'spider', 'google', 'bing', 'yahoo', 'baidu',
                    'slurp', 'duckduckbot', 'yandexbot', 'facebookexternalhit',
                    'twitterbot', 'linkedinbot', 'whatsapp', 'telegram',
                    'headless', 'phantomjs', 'puppeteer', 'playwright', 'selenium']
    
    user_agent_lower = user_agent.lower()
    if any(pattern in user_agent_lower for pattern in bot_patterns):
        print(f"🤖 Bot detected via User-Agent: {user_agent}")
        return True
    
    # Known Googlebot IP ranges (66.249.64.0/19)
    if ip_address and ip_address.startswith('66.249.'):
        print(f"🤖 Bot detected via Googlebot IP: {ip_address}")
        return True
    
    return False

def lambda_handler(event, context):
    try:
        if isinstance(event.get('body'), str):
            body = json.loads(event['body'])
        else:
            body = event
        
        
        action = body.get('action')
        ip_address = get_client_ip(event, body)
        user_agent = body.get('userAgent', '')
        
        # Skip bot requests entirely
        if is_bot(user_agent, ip_address):
            print(f"🤖 Skipping bot request from IP: {ip_address}")
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'usage': 0,
                    'bot_detected': True,
                    'message': 'Bot request ignored'
                })
            }
        screen_resolution = body.get('screenResolution', '')
        timezone_offset = body.get('timezone', '')
        language = body.get('language', '')
        color_depth = body.get('colorDepth', '')
        pixel_ratio = body.get('pixelRatio', '')
        platform = body.get('platform', '')
        canvas_fp = body.get('canvasFingerprint', '')
        webgl_fp = body.get('webglFingerprint', '')
        audio_fp = body.get('audioFingerprint', '')
        hardware_concurrency = body.get('hardwareConcurrency', '')
        device_memory = body.get('deviceMemory', '')
        
        if not ip_address:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'IP address required'})
            }
        
        # Create comprehensive device fingerprint
        fingerprint_data = f"{ip_address}"
        device_fingerprint = hashlib.sha256(fingerprint_data.encode()).hexdigest()[:16]
        print(f"DEBUG: fingerprint_data={fingerprint_data}")
        print(f"DEBUG: device_fingerprint={device_fingerprint}")
        
        # Initialize DynamoDB
        dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
        table = dynamodb.Table('stockiq-user-tracking')
        
        # Use device fingerprint + date as key for anonymous users (daily limits)
        date = body.get('date', datetime.now(timezone.utc).strftime('%Y-%m-%d'))
        user_key = f"fp_{device_fingerprint}#{date}"
        subnet_key = f"subnet_{get_subnet(ip_address)}@{date}"  # "@" not "#": keeps these out of the daily usage email
        print(f"DEBUG: user_key={user_key}, action={action}")

        # Block cloud-hosting ranges and networks that already used their daily anonymous allowance
        if action in ('get_usage', 'increment_usage'):
            if is_blocked_ip(ip_address):
                return blocked_response('cloud IP range', ip_address)
            try:
                subnet_usage = int(table.get_item(Key={'user_date': subnet_key}).get('Item', {}).get('usage_count', 0))
            except Exception:
                subnet_usage = 0
            if subnet_usage >= SUBNET_DAILY_LIMIT:
                return blocked_response(f'subnet limit {subnet_usage}/{SUBNET_DAILY_LIMIT}', ip_address)
            now_t = datetime.now(timezone.utc)
            in_window, today_n = site_counts(table, date, now_t)
            if in_window >= ANON_WINDOW_LIMIT or today_n >= ANON_DAY_LIMIT:
                return blocked_response(f'site-wide limit: {in_window} in {ANON_WINDOW_MIN} min, {today_n} today', ip_address)

        if action == 'get_usage':
            try:
                response = table.get_item(Key={'user_date': user_key})
                usage = int(response.get('Item', {}).get('usage_count', 0))
            except:
                usage = 0
                
            return {
                'statusCode': 200,
                'body': json.dumps({'usage': usage})
            }
                
        elif action == 'increment_usage':
            try:
                timestamp = datetime.now(timezone.utc).isoformat()
                
                response = table.get_item(Key={'user_date': user_key})
                if 'Item' in response:
                    current_usage = int(response['Item']['usage_count'])
                    new_usage = current_usage + 1
                    table.update_item(
                        Key={'user_date': user_key},
                        UpdateExpression='SET usage_count = :usage, updated_at = :timestamp',
                        ExpressionAttributeValues={
                            ':usage': new_usage,
                            ':timestamp': timestamp
                        }
                    )
                else:
                    new_usage = 1
                    table.put_item(Item={
                        'user_date': user_key,
                        'usage_count': new_usage,
                        'ip_address': ip_address,
                        'device_fingerprint': device_fingerprint,
                        'userAgent': user_agent,
                        'screenResolution': screen_resolution,
                        'timezone_offset': timezone_offset,
                        'language': language,
                        'date': date,
                        'updated_at': timestamp
                    })

                # Count it for the whole site's ceiling (a window and the day; kept 3 days)
                ttl = int(datetime.now(timezone.utc).timestamp()) + 3 * 86400
                for key in (window_key(date, datetime.now(timezone.utc)), f"anonday@{date}"):
                    table.update_item(Key={'user_date': key}, UpdateExpression='ADD usage_count :one SET updated_at = :timestamp, #t = :ttl',
                                      ExpressionAttributeNames={'#t': 'ttl'}, ExpressionAttributeValues={':one': 1, ':timestamp': timestamp, ':ttl': ttl})
                _CACHE.pop('c', None)
                # Count anonymous analyses per network for the subnet limit
                table.update_item(
                    Key={'user_date': subnet_key},
                    UpdateExpression='ADD usage_count :one SET updated_at = :timestamp',
                    ExpressionAttributeValues={':one': 1, ':timestamp': timestamp}
                )

                return {
                    'statusCode': 200,
                    'body': json.dumps({'usage': new_usage})
                }
            except Exception as e:
                print(f"Error incrementing usage: {e}")
                return {
                    'statusCode': 500,
                    'body': json.dumps({'error': str(e)})
                }
        else:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Invalid action'})
            }
            
    except Exception as e:
        print(f"Error: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': 'Internal server error'})
        }
