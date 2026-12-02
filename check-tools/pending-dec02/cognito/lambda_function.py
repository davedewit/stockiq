import json
import boto3
import os
import urllib.request
import urllib.parse

def lambda_handler(event, context):
    print(f"Trigger source: {event.get('triggerSource')}")
    
    if event['triggerSource'] in ['CustomMessage_SignUp', 'CustomMessage_ResendCode']:
        code = event['request']['codeParameter']
        email = event['request']['userAttributes']['email']
        
        # Override Cognito's default message (no SendGrid). The address is encoded (Admin #39, 2 Dec 2026): a + in it read as a space
        event['response']['emailSubject'] = 'Verify your StockIQ account'
        event['response']['emailMessage'] = f"Your verification code is {code}. You can also verify by clicking this link: https://stockiq.tech/signup.html?activate=true&code={code}&email={urllib.parse.quote(email, safe='@')}"
    
    return event
