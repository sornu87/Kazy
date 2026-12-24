"""SMS adapter. No real delivery unless explicitly configured. Never log OTP."""
import base64
import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from django.conf import settings

class SmsUnavailable(Exception):
    pass

def send_code(phone, code):
    if settings.KAZY_SMS_BACKEND=="development":
        if not settings.DEBUG or not settings.KAZY_DEV_OTP:
            raise SmsUnavailable()
        return
    if settings.KAZY_SMS_BACKEND!="twilio":
        raise SmsUnavailable()
    account=os.environ.get("TWILIO_ACCOUNT_SID","")
    api_key=os.environ.get("TWILIO_API_KEY_SID","")
    secret=os.environ.get("TWILIO_API_KEY_SECRET","")
    service=os.environ.get("TWILIO_MESSAGING_SERVICE_SID","")
    if not all([account,api_key,secret,service]) or not account.startswith("AC") or not account[2:].isalnum():
        raise SmsUnavailable()
    # Fixed HTTPS endpoint, API key authentication; do not expose provider response to caller.
    auth=base64.b64encode(f"{api_key}:{secret}".encode()).decode()
    data=urlencode({"To":phone,"MessagingServiceSid":service,"Body":f"Kazy: o seu código é {code}. Expira em 5 minutos. Não partilhe."}).encode()
    req=Request(f"https://api.twilio.com/2010-04-01/Accounts/{account}/Messages.json",data=data,headers={"Authorization":"Basic "+auth,"Content-Type":"application/x-www-form-urlencoded"},method="POST")
    try:
        with urlopen(req,timeout=10) as res:
            if res.status!=201 or not json.load(res).get("sid"): raise SmsUnavailable()
    except Exception:
        raise SmsUnavailable() from None
