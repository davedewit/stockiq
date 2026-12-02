import time
import boto3
from botocore.config import Config
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


dynamodb = boto3.resource('dynamodb', config=Config(retries={'max_attempts': 10, 'mode': 'adaptive'}))
ses = boto3.client('ses', region_name='us-east-1')

SENDER_EMAIL = 'noreply@stockiq.tech'
RECIPIENT_EMAIL = 'usage-report@stockiq.tech'
user_tracking_table = dynamodb.Table('stockiq-user-tracking')

def lambda_handler(event, context):
    print("Starting daily anonymous usage report")
    use_today = event.get('use_today', False)
    target_date = datetime.now(timezone.utc) if use_today else datetime.now(timezone.utc) - timedelta(days=1)
    today_date = target_date.strftime('%Y-%m-%d')
    print(f"Target date: {today_date}")
    
    try:
        # One scan, page by page, a little at a time (2 Dec 2026, Admin #44): two unpaged scans read the whole table in a burst at
        # 17:00 UTC, throttling visitors' usage reads (3 a day), and each stopped at the first 1 MB (the table was 0.96 MB).
        print("Scanning the day's rows")
        day_rows, kw = [], {'FilterExpression': 'contains(user_date, :date)', 'ExpressionAttributeValues': {':date': f'#{today_date}'}, 'Limit': 300}
        while True:
            page = user_tracking_table.scan(**kw)
            day_rows += page.get('Items', [])
            if 'LastEvaluatedKey' not in page:
                break
            kw['ExclusiveStartKey'] = page['LastEvaluatedKey']
            time.sleep(0.8)
        anon_items = [i for i in day_rows if str(i.get('user_date', '')).startswith('fp_')]
        anon_total = sum(int(item.get('usage_count', 0)) for item in anon_items)
        print(f"Found {len(anon_items)} anonymous users with {anon_total} analyses")
        
        user_items = [i for i in day_rows if not str(i.get('user_date', '')).startswith(('fp_', 'bot_blocked')) and '#registration' not in str(i.get('user_date', ''))]
        user_total = sum(int(item.get('usage_count', 0)) for item in user_items)
        print(f"Found {len(user_items)} logged-in users with {user_total} analyses")
        
        sydney_tz = ZoneInfo('Australia/Sydney')
        sydney_time = target_date.astimezone(sydney_tz)
        
        # Which anonymous rows look automated (2 Dec 2026): a search engine's own address, or one of 8 or more first analyses from
        # different addresses in the same minute (a scripted browser behind a pool of home-internet addresses: 44 in one minute on 28 Nov)
        from collections import Counter
        CRAWLERS = ('66.249.', '116.179.', '43.172.', '43.173.', '43.119.', '47.82.')
        per_min = Counter(str(i.get('updated_at', ''))[:16] for i in anon_items)
        def kind(i):
            ip = str(i.get('ip_address', ''))
            return 'crawler' if ip.startswith(CRAWLERS) else 'burst' if per_min[str(i.get('updated_at', ''))[:16]] >= 8 else ''
        people = [i for i in anon_items if not kind(i)]
        people_total = sum(int(i.get('usage_count', 0)) for i in people)
        body = f"Daily Usage Report for {today_date}\n\n"
        body += f"=== SUMMARY ===\n"
        body += f"Anonymous: {anon_total} analyses ({len(anon_items)} users)\n"
        body += f"  of which likely people: {people_total} ({len(people)}); automated (crawlers, or 8+ in one minute): {anon_total - people_total}\n"
        body += f"Logged-in: {user_total} analyses ({len(user_items)} users)\n"
        body += f"Total: {anon_total + user_total} analyses\n"
        
        # Check for blocked bots today
        try:
            bot_response = user_tracking_table.get_item(Key={'user_date': f'bot_blocked#{today_date}'})
            bot_item = bot_response.get('Item', {})
            bot_count = int(bot_item.get('block_count', 0))
            last_bot_ip = bot_item.get('last_ip', 'N/A')
            if bot_count > 0:
                bot_range = bot_item.get('last_range', 'unknown')
                body += f"🤖 Bots blocked: {bot_count} requests (last IP: {last_bot_ip}, range: {bot_range})\n"
        except Exception:
            pass
        body += "\n"
        
        body += f"=== ANONYMOUS USERS ===\n"
        if anon_items:
            for item in sorted(anon_items, key=lambda x: x.get('updated_at', ''), reverse=True):
                ip = item.get('ip_address', 'Unknown')
                k = kind(item)
                bot_tag = ' 🤖 BOT (search crawler)' if k == 'crawler' else ' 🤖 BURST (8+ in one minute)' if k == 'burst' else ''
                body += f"  {item.get('device_fingerprint', 'Unknown')} | IP: {ip}{bot_tag} | Usage: {item.get('usage_count', 0)} | {item.get('updated_at', 'Unknown')}\n"
        else:
            body += "  No anonymous usage\n"
        
        body += f"\n=== LOGGED-IN USERS ===\n"
        if user_items:
            for item in sorted(user_items, key=lambda x: int(x.get('usage_count', 0)), reverse=True):
                email = item.get('user_date', '').split('#')[0]
                body += f"  {email} | Usage: {item.get('usage_count', 0)}\n"
        else:
            body += "  No logged-in usage\n"
        
        body += f"\nReport date: {sydney_time.strftime('%Y-%m-%d %H:%M:%S %Z')}"
        total_analyses = anon_total + user_total
    except Exception as e:
        print(f"Error building report: {str(e)}")
        import traceback
        traceback.print_exc()
        body = f"Error: {str(e)}"
        total_analyses = 0
    
    print(f"Sending email with {total_analyses} analyses")
    try:
        ses.send_email(
            Source=SENDER_EMAIL,
            Destination={'ToAddresses': [RECIPIENT_EMAIL]},
            Message={
                'Subject': {'Data': f'StockIQ: Daily Usage Report - {total_analyses} Analyses'},
                'Body': {'Text': {'Data': f'{body}\n\n---\nGenerated by: stockiq-usage-report-emailed'}}
            }
        )
        print("Email sent successfully")
    except Exception as e:
        print(f"Error sending email: {str(e)}")
        import traceback
        traceback.print_exc()
        raise
    
    return {'statusCode': 200, 'body': f'Sent usage report: {total_analyses} analyses'}
