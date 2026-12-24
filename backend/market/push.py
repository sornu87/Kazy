"""Bounded outbox worker with lease, retries and Expo receipt handling. Generic payload, no PII."""
import json
from datetime import timedelta
from urllib.request import Request,urlopen
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from .models import PushDelivery,PushDevice

MAX_ATTEMPTS=5
def expo(path,payload):
    req=Request("https://exp.host/--/api/v2/push/"+path,data=json.dumps(payload).encode(),headers={
        "Content-Type":"application/json","Accept":"application/json","Authorization":"Bearer "+settings.KAZY_EXPO_ACCESS_TOKEN},method="POST")
    with urlopen(req,timeout=10) as res:return json.load(res)["data"]

def eligible(row):
    d=row.device;s=d.session
    return d.active and s.user_id==row.notification.user_id and s.user.is_active and not s.revoked_at and s.expires_at>timezone.now()

def claim():
    with transaction.atomic():
        now=timezone.now()
        row=PushDelivery.objects.select_for_update(skip_locked=True).filter(status__in=["PENDING","SENDING","TICKET"],next_at__lte=now).order_by("next_at","pk").first()
        if not row:return None
        row=PushDelivery.objects.select_related("device__session__user","notification").get(pk=row.pk)
        if not eligible(row) or settings.KAZY_PUSH_MODE=="disabled":
            row.status="SKIPPED";row.error="DEVICE_INACTIVE";row.save(update_fields=["status","error","updated_at"]);return False
        if row.attempts>=MAX_ATTEMPTS:
            row.status="FAILED";row.error="RETRY_LIMIT";row.save(update_fields=["status","error","updated_at"]);return False
        row.attempts+=1;row.status="SENDING";row.next_at=now+timedelta(minutes=2);row.save(update_fields=["attempts","status","next_at","updated_at"])
        return row

def complete(row,status,error="",ticket="",delay=0):
    # A token rebind/revoke cannot revive a cancelled delivery.
    updates={"status":status,"error":error,"next_at":timezone.now()+timedelta(seconds=delay),"updated_at":timezone.now()}
    if ticket:updates["ticket"]=ticket
    PushDelivery.objects.filter(pk=row.pk,status="SENDING",attempts=row.attempts).update(**updates)
    if error=="DeviceNotRegistered":PushDevice.objects.filter(pk=row.device_id,session_id=row.device.session_id).update(active=False)

def process(row):
    if not eligible(row):complete(row,"SKIPPED","DEVICE_INACTIVE");return
    if settings.KAZY_PUSH_MODE=="sandbox":complete(row,"SIMULATED");return
    try:
        if row.ticket:
            result=expo("getReceipts",{"ids":[row.ticket]}).get(row.ticket)
            if not result:complete(row,"TICKET",delay=60);return
        else:
            result=expo("send",{"to":row.device.token,"title":"Kazy","body":"Tem uma nova actualização. Abra o Kazy.","data":{"kind":"inbox"},"ttl":3600})
            if isinstance(result,list):result=result[0]
            if result.get("status")=="ok" and result.get("id"):
                complete(row,"TICKET",ticket=result["id"],delay=60);return
        if result.get("status")=="ok":complete(row,"ACCEPTED");return
        error=result.get("details",{}).get("error","PROVIDER_ERROR")
        if error=="MessageRateExceeded":complete(row,"PENDING",error,delay=60*row.attempts)
        else:complete(row,"FAILED",error if error in ("DeviceNotRegistered","InvalidCredentials","MessageTooBig") else "PROVIDER_ERROR")
    except Exception:
        # Network timeout can result in duplicate pushes. Inbox remains single-source-of-truth.
        complete(row,"TICKET" if row.ticket else "PENDING","TRANSIENT",delay=30*row.attempts)

def dispatch(limit=50):
    processed=0
    for _ in range(limit):
        row=claim()
        if row is None:break
        if row:process(row)
        processed+=1
    return processed
