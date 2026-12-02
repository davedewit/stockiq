import json
import boto3
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib

# AWS setup
dynamodb = boto3.resource('dynamodb')
users_table = dynamodb.Table('stockiq-user-tracking')

def lambda_handler(event, context):
    """Handle user trial and subscription management"""
    try:
        # Handle Function URL calls (HTTP requests)
        if 'body' in event:
            try:
                if isinstance(event['body'], str):
                    body = json.loads(event['body'])
                else:
                    body = event['body']
            except:
                body = {}
        else:
            body = event
        
        action = body.get('action')
        
        if action == 'register':
            return register_user(body)
        elif action == 'check_trial_status':
            return check_trial_status(body)
        elif action == 'get_usage':
            return get_usage(body)
        elif action == 'increment_usage':
            return increment_usage(body)
        elif action == 'get_subscription_status':
            return get_subscription_status(body)
        elif action == 'update_auto_delete':
            return update_auto_delete(body)
        else:
            return error_response(400, 'Invalid action')
            
    except Exception as e:
        print(f"Error: {str(e)}")
        return error_response(500, f'Internal server error: {str(e)}')

def register_user(data):
    """Register a new user with 3-day trial"""
    email = data.get('email')
    name = data.get('name', '')
    ip_address = data.get('ipAddress', '')
    user_agent = data.get('userAgent', '')
    screen_resolution = data.get('screenResolution', '')
    user_timezone = data.get('timezone', '')
    language = data.get('language', '')
    
    if not email:
        return error_response(400, 'Email required')
    
    try:
        now = datetime.now(timezone.utc)
        today = now.strftime('%Y-%m-%d')
        
        # Check if user already exists
        try:
            response = users_table.get_item(Key={'user_date': f'{email}#registration'})
            if 'Item' in response:
                # User already exists, return existing trial status
                return check_trial_status({'email': email})
        except:
            pass
        
        # Check for duplicate trials using device fingerprint
        print(f"Checking for duplicate trial - IP: {ip_address}, Email: {email}")
        duplicate_check_result = check_for_duplicate_trial(ip_address, user_agent, screen_resolution, user_timezone)
        print(f"Duplicate check result: {duplicate_check_result}")
        
        if duplicate_check_result['blocked'] and not BLOCK_DUPLICATE_TRIALS:
            # 2 Dec 2026: until now this check always failed ("name" is a reserved word in its scan) and nobody was ever blocked.
            # Turning it on would refuse anyone whose address had an active account in the last 30 days (households, offices,
            # phone networks), so for now it is only logged; the count decides whether it is ever switched on.
            print(f"WOULD HAVE BLOCKED a trial (duplicate check, not enforced): {duplicate_check_result.get('reason', '')[:200]}")
        if duplicate_check_result['blocked'] and BLOCK_DUPLICATE_TRIALS:
            print(f"BLOCKING registration for {email} due to duplicate IP: {ip_address}")
            
            # Send detailed email notification
            send_blocking_notification({
                'blocked_email': email,
                'blocked_name': name,
                'ip_address': ip_address,
                'user_agent': user_agent,
                'screen_resolution': screen_resolution,
                'timezone': user_timezone,
                'language': language,
                'blocking_reason': duplicate_check_result['reason'],
                'existing_users': duplicate_check_result['existing_users'],
                'recent_registrations': duplicate_check_result['recent_registrations'],
                'timestamp': now.isoformat()
            })
            
            return error_response(429, 'Free trial limit reached. Please contact support if you believe this is an error.')
        
        print(f"ALLOWING registration for {email} - no duplicates found")
        
        # Create registration record with 3-day trial
        trial_end_date = now + timedelta(days=3)
        
        registration_item = {
            'user_date': f'{email}#registration',
            'email': email,
            'name': name,
            'registrationTime': now.isoformat(),
            'trialStartDate': now.strftime('%Y-%m-%d'),
            'trialEndDate': trial_end_date.strftime('%Y-%m-%d'),
            'dailyLimit': 5,
            'subscriptionStatus': 'trial',
            'planType': 'trial',
            'ipAddress': ip_address,
            'userAgent': user_agent,
            'screenResolution': screen_resolution,
            'timezone': user_timezone,
            'language': language,
            'updated_at': now.isoformat()
        }
        
        users_table.put_item(Item=registration_item)
        
        # Create today's usage record
        usage_item = {
            'user_date': f'{email}#{today}',
            'email': email,
            'date': today,
            'usage_count': 0,
            'dailyLimit': 5,
            'trialEndDate': trial_end_date.strftime('%Y-%m-%d'),
            'subscriptionStatus': 'trial',
            'planType': 'trial',
            'updated_at': now.isoformat()
        }
        
        users_table.put_item(Item=usage_item)
        
        return success_response({
            'success': True,
            'message': 'User registered successfully',
            'trialEndDate': trial_end_date.strftime('%Y-%m-%d'),
            'daysRemaining': 3
        })
        
    except Exception as e:
        print(f"Registration error: {str(e)}")
        return error_response(500, 'Failed to register user')

def check_trial_status(data):
    """Check user's trial status with 3-day limit"""
    email = data.get('email')
    
    if not email:
        return error_response(400, 'Email required')
    
    try:
        now = datetime.now(timezone.utc)
        
        # Get user registration record
        response = users_table.get_item(Key={'user_date': f'{email}#registration'})
        
        if 'Item' not in response:
            # User not registered, return inactive trial
            return success_response({
                'success': True,
                'isTrialActive': False,
                'daysRemaining': 0,
                'hoursRemaining': 0,
                'dailyLimit': 5,
                'subscriptionStatus': 'none',
                'planType': 'none'
            })
        
        user_record = response['Item']
        subscription_status = user_record.get('subscriptionStatus', 'trial')
        plan_type = user_record.get('planType', 'trial')
        
        # If user has active subscription, return subscription status
        if subscription_status == 'active':
            expiry_date_str = user_record.get('expiryDate')
            if expiry_date_str:
                expiry_date = datetime.strptime(expiry_date_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
                time_remaining = expiry_date - now
                
                if time_remaining.total_seconds() > 0:
                    days_remaining = time_remaining.days
                    hours_remaining = int(time_remaining.total_seconds() / 3600)
                    daily_limit = user_record.get('dailyLimit', 50)
                    
                    return success_response({
                        'success': True,
                        'isTrialActive': True,  # Active subscription counts as "trial active"
                        'daysRemaining': days_remaining,
                        'hoursRemaining': hours_remaining,
                        'dailyLimit': daily_limit,
                        'subscriptionStatus': subscription_status,
                        'planType': plan_type,
                        'expiryDate': expiry_date_str,
                        'autoDeleteDays': user_record.get('autoDeleteDays') or ('never' if user_record.get('subscriptionStatus') == 'active' else '30')
                    })
        
        # Check 3-day trial status
        trial_end_date_str = user_record.get('trialEndDate')
        if not trial_end_date_str:
            # Old user without trial end date, set it to 3 days from registration
            registration_time_str = user_record.get('registrationTime')
            if registration_time_str:
                registration_time = datetime.fromisoformat(registration_time_str.replace('Z', '+00:00'))
                trial_end_date = registration_time + timedelta(days=3)
                trial_end_date_str = trial_end_date.strftime('%Y-%m-%d')
                
                # Update the record with trial end date
                users_table.update_item(
                    Key={'user_date': f'{email}#registration'},
                    UpdateExpression='SET trialEndDate = :end_date',
                    ExpressionAttributeValues={':end_date': trial_end_date_str}
                )
            else:
                # No registration time, trial expired
                return success_response({
                    'success': True,
                    'isTrialActive': False,
                    'daysRemaining': 0,
                    'hoursRemaining': 0,
                    'dailyLimit': 5,
                    'subscriptionStatus': 'expired',
                    'planType': 'trial'
                })
        
        # Parse trial end date
        trial_end_date = datetime.strptime(trial_end_date_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        # Set to end of day
        trial_end_date = trial_end_date.replace(hour=23, minute=59, second=59)
        
        # Calculate time remaining
        time_remaining = trial_end_date - now
        
        if time_remaining.total_seconds() > 0:
            # Trial is still active
            days_remaining = time_remaining.days
            hours_remaining = int(time_remaining.total_seconds() / 3600)
            
            return success_response({
                'success': True,
                'isTrialActive': True,
                'daysRemaining': days_remaining,
                'hoursRemaining': hours_remaining,
                'dailyLimit': 5,
                'subscriptionStatus': subscription_status,
                'planType': plan_type,
                'trialEndDate': trial_end_date_str,
                'autoDeleteDays': user_record.get('autoDeleteDays') or ('never' if user_record.get('subscriptionStatus') == 'active' else '30')
            })
        else:
            # 3-day trial has expired
            return success_response({
                'success': True,
                'isTrialActive': False,
                'daysRemaining': 0,
                'hoursRemaining': 0,
                'dailyLimit': 5,
                'subscriptionStatus': 'expired',
                'planType': 'trial',
                'trialEndDate': trial_end_date_str
            })
            
    except Exception as e:
        print(f"Trial status check error: {str(e)}")
        return error_response(500, 'Failed to check trial status')

def get_usage(data):
    """Get user's daily usage count"""
    email = data.get('email')
    date = data.get('date', datetime.now(timezone.utc).strftime('%Y-%m-%d'))
    
    if not email:
        return error_response(400, 'Email required')
    
    try:
        response = users_table.get_item(Key={'user_date': f'{email}#{date}'})
        
        if 'Item' in response:
            usage_count = int(response['Item'].get('usage_count', 0))
        else:
            usage_count = 0
        
        return success_response({
            'success': True,
            'usage': usage_count,
            'date': date
        })
        
    except Exception as e:
        print(f"Usage check error: {str(e)}")
        return error_response(500, 'Failed to get usage')

def increment_usage(data):
    """Increment user's daily usage count"""
    email = data.get('email')
    date = data.get('date', datetime.now(timezone.utc).strftime('%Y-%m-%d'))
    
    if not email:
        return error_response(400, 'Email required')
    
    try:
        now = datetime.now(timezone.utc)
        
        # Get user's daily limit from registration record
        reg_response = users_table.get_item(Key={'user_date': f'{email}#registration'})
        daily_limit = 5  # Default for trial users
        subscription_status = 'trial'
        plan_type = 'trial'
        
        if 'Item' in reg_response:
            daily_limit = reg_response['Item'].get('dailyLimit', 5)
            subscription_status = reg_response['Item'].get('subscriptionStatus', 'trial')
            plan_type = reg_response['Item'].get('planType', 'trial')
        
        # Update or create usage record
        response = users_table.update_item(
            Key={'user_date': f'{email}#{date}'},
            UpdateExpression='ADD usage_count :inc SET email = :email, #date = :date, dailyLimit = :limit, subscriptionStatus = :status, planType = :plan, updated_at = :timestamp',
            ExpressionAttributeNames={'#date': 'date'},
            ExpressionAttributeValues={
                ':inc': 1,
                ':email': email,
                ':date': date,
                ':limit': daily_limit,
                ':status': subscription_status,
                ':plan': plan_type,
                ':timestamp': now.isoformat()
            },
            ReturnValues='ALL_NEW'
        )
        
        new_usage = int(response['Attributes'].get('usage_count', 1))
        
        return success_response({
            'success': True,
            'usage': new_usage,
            'dailyLimit': daily_limit,
            'remaining': max(0, daily_limit - new_usage)
        })
        
    except Exception as e:
        print(f"Usage increment error: {str(e)}")
        return error_response(500, 'Failed to increment usage')

def update_auto_delete(data):
    """Update user's auto-delete setting"""
    email = data.get('email')
    auto_delete_days = data.get('autoDeleteDays')
    
    if not email:
        return error_response(400, 'Email required')
    
    if auto_delete_days is None:
        return error_response(400, 'autoDeleteDays required')
    
    try:
        now = datetime.now(timezone.utc)
        
        # Update the registration record with autoDeleteDays
        users_table.update_item(
            Key={'user_date': f'{email}#registration'},
            UpdateExpression='SET autoDeleteDays = :days, updated_at = :timestamp',
            ExpressionAttributeValues={
                ':days': str(auto_delete_days),
                ':timestamp': now.isoformat()
            }
        )
        
        return success_response({
            'success': True,
            'message': 'Auto-delete setting updated',
            'autoDeleteDays': auto_delete_days
        })
        
    except Exception as e:
        print(f"Update auto-delete error: {str(e)}")
        return error_response(500, 'Failed to update auto-delete setting')

def get_subscription_status(data):
    """Get user's subscription status"""
    email = data.get('email')
    
    if not email:
        return error_response(400, 'Email required')
    
    try:
        response = users_table.get_item(Key={'user_date': f'{email}#registration'})
        
        if 'Item' not in response:
            return success_response({
                'success': True,
                'hasPaid': False,
                'subscriptionStatus': 'none',
                'planType': 'none'
            })
        
        user_record = response['Item']
        subscription_status = user_record.get('subscriptionStatus', 'trial')
        plan_type = user_record.get('planType', 'trial')
        
        # Check if subscription is active and not expired
        has_paid = False
        print(f"Checking subscription: status={subscription_status}, plan={plan_type}")
        if subscription_status == 'active':
            # Admin users always have paid access
            if plan_type == 'admin':
                print(f"Admin user detected, setting hasPaid=True")
                has_paid = True
            else:
                expiry_date_str = user_record.get('expiryDate')
                if expiry_date_str:
                    expiry_date = datetime.strptime(expiry_date_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
                    now = datetime.now(timezone.utc)
                    has_paid = expiry_date > now
                    print(f"Regular user: expiry={expiry_date_str}, hasPaid={has_paid}")
        
        return success_response({
            'success': True,
            'hasPaid': has_paid,
            'subscriptionStatus': subscription_status,
            'planType': plan_type,
            'expiryDate': user_record.get('expiryDate')
        })
        
    except Exception as e:
        print(f"Subscription status error: {str(e)}")
        return error_response(500, 'Failed to get subscription status')


BLOCK_DUPLICATE_TRIALS = False   # see the caller: logged, not enforced (2 Dec 2026)


def check_for_duplicate_trial(ip_address, user_agent, screen_resolution, user_timezone):
    """Check if this IP address has already used a trial within 4 days OR is currently used by existing users"""
    if not ip_address:
        return {'blocked': False, 'reason': 'No IP address provided'}
    
    try:
        print(f"🔍 Checking for duplicate trial - IP: {ip_address}")
        
        # One query on the table's ipAddress-index (2 Dec 2026, Admin #34): the two full scans this replaced read every row of the
        # table at each sign-up, throttled other visitors' usage reads, and stopped at the first 1 MB (the table was 0.96 MB)
        from boto3.dynamodb.conditions import Key as _Key, Attr as _Attr
        found, kw = [], {'IndexName': 'ipAddress-index', 'KeyConditionExpression': _Key('ipAddress').eq(ip_address),
                         'FilterExpression': _Attr('user_date').contains('#registration')}
        while True:
            page = users_table.query(**kw)
            found += page.get('Items', [])
            if 'LastEvaluatedKey' not in page:
                break
            kw['ExclusiveStartKey'] = page['LastEvaluatedKey']
        registration_response = {'Items': found}      # Check 1: recent registrations from this IP within 4 days
        current_users_response = {'Items': found}     # Check 2: any existing users with this IP

        now = datetime.now(timezone.utc)
        recent_registrations = []
        existing_users = []
        
        # Process recent registrations (4-day rule)
        for item in registration_response.get('Items', []):
            email = item.get('email', 'unknown')
            name = item.get('name', 'Unknown')
            reg_time_str = item.get('registrationTime', '')
            subscription_status = item.get('subscriptionStatus', 'trial')
            plan_type = item.get('planType', 'trial')
            
            if not reg_time_str:
                continue
                
            # Handle different datetime formats
            try:
                if reg_time_str.endswith('Z'):
                    reg_time = datetime.fromisoformat(reg_time_str.replace('Z', '+00:00'))
                elif '+' in reg_time_str or reg_time_str.endswith('00:00'):
                    reg_time = datetime.fromisoformat(reg_time_str)
                else:
                    # Assume UTC if no timezone info
                    reg_time = datetime.fromisoformat(reg_time_str).replace(tzinfo=timezone.utc)
            except:
                # Skip if we can't parse the date
                continue
                
            days_since_reg = (now - reg_time).days
            hours_since_reg = (now - reg_time).total_seconds() / 3600
            
            # Block if same IP registered within 4 days
            if days_since_reg <= 4:
                recent_registrations.append({
                    'email': email,
                    'name': name,
                    'registration_date': reg_time.strftime('%Y-%m-%d %H:%M:%S UTC'),
                    'days_ago': days_since_reg,
                    'hours_ago': round(hours_since_reg, 1),
                    'subscription_status': subscription_status,
                    'plan_type': plan_type
                })
        
        # Process existing users with this IP (only block if active within 30 days)
        for item in current_users_response.get('Items', []):
            email = item.get('email', 'unknown')
            name = item.get('name', 'Unknown')
            last_login = item.get('lastLoginTime', '')
            registration_time = item.get('registrationTime', '')
            subscription_status = item.get('subscriptionStatus', 'trial')
            plan_type = item.get('planType', 'trial')
            
            # Skip if this user is already counted in recent registrations
            if any(reg['email'] == email for reg in recent_registrations):
                continue
            
            # Check if user has been active recently (30 days)
            user_is_active = False
            last_activity = None
            
            if last_login:
                try:
                    # Parse last login time
                    if last_login.endswith('Z'):
                        login_time = datetime.fromisoformat(last_login.replace('Z', '+00:00'))
                    elif '+' in last_login:
                        login_time = datetime.fromisoformat(last_login)
                    else:
                        login_time = datetime.fromisoformat(last_login).replace(tzinfo=timezone.utc)
                    
                    days_since_login = (now - login_time).days
                    if days_since_login <= 30:  # Active within 30 days
                        user_is_active = True
                        last_activity = login_time.strftime('%Y-%m-%d %H:%M:%S UTC')
                        print(f"👤 User {email} active {days_since_login} days ago - blocking IP")
                    else:
                        print(f"💤 User {email} inactive for {days_since_login} days - allowing IP reuse")
                except Exception as e:
                    print(f"⚠️ Could not parse login time for {email}: {e}")
            
            # If no login time, check if registration was recent (within 30 days)
            if not user_is_active and registration_time:
                try:
                    if registration_time.endswith('Z'):
                        reg_time = datetime.fromisoformat(registration_time.replace('Z', '+00:00'))
                    elif '+' in registration_time:
                        reg_time = datetime.fromisoformat(registration_time)
                    else:
                        reg_time = datetime.fromisoformat(registration_time).replace(tzinfo=timezone.utc)
                    
                    days_since_reg = (now - reg_time).days
                    if days_since_reg <= 30:  # Registered within 30 days but never logged in
                        user_is_active = True
                        last_activity = reg_time.strftime('%Y-%m-%d %H:%M:%S UTC') + ' (registration)'
                        print(f"🆕 User {email} registered {days_since_reg} days ago, never logged in - blocking IP")
                    else:
                        print(f"🕰️ User {email} registered {days_since_reg} days ago, never logged in - allowing IP reuse")
                except Exception as e:
                    print(f"⚠️ Could not parse registration time for {email}: {e}")
            
            # Only add to blocking list if user is considered active
            if user_is_active:
                existing_users.append({
                    'email': email,
                    'name': name,
                    'last_activity': last_activity,
                    'subscription_status': subscription_status,
                    'plan_type': plan_type
                })
        
        # Determine if we should block
        if recent_registrations or existing_users:
            reason_parts = []
            if recent_registrations:
                reason_parts.append(f"{len(recent_registrations)} recent registration(s) within 4 days")
            if existing_users:
                reason_parts.append(f"{len(existing_users)} existing user(s) currently using this IP")
            
            reason = f"IP address has {' and '.join(reason_parts)}"
            
            print(f"🚫 BLOCKING IP {ip_address}: {reason}")
            return {
                'blocked': True,
                'reason': reason,
                'recent_registrations': recent_registrations,
                'existing_users': existing_users
            }
        else:
            print(f"✅ ALLOWING IP {ip_address} - no conflicts found")
            return {
                'blocked': False,
                'reason': 'No conflicts found'
            }
        
    except Exception as e:
        print(f"Duplicate check error: {str(e)}")
        return {'blocked': False, 'reason': f'Check failed: {str(e)}'}  # Allow registration if check fails

def success_response(data):
    """Return success response"""
    return {
        'statusCode': 200,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        },
        'body': json.dumps(data, default=str)
    }

def error_response(status_code, message):
    """Return error response"""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        },
        'body': json.dumps({'success': False, 'error': message})
    }