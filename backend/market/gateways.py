"""Local-only M-Pesa/e-Mola simulators. NOT the providers' real API protocols."""
import hashlib
import hmac
import json
import uuid
from django.conf import settings

GATEWAYS=("mpesa","emola")
def reference(gateway,kind):
    if gateway not in GATEWAYS:raise ValueError("Unknown gateway")
    return f"SBX-{gateway.upper()}-{kind}-{uuid.uuid4().hex}"
def canonical(body):
    return json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def signature(gateway,body):
    # Domain-separated local sandbox secret; never accept these signatures in production.
    key=hmac.new(settings.SECRET_KEY.encode(),f"kazy-sandbox:{gateway}".encode(),hashlib.sha256).digest()
    return hmac.new(key,canonical(body),hashlib.sha256).hexdigest()
def callback(payment,outcome):
    return {"event_id":f"SBX-{payment.reference}-{outcome}","reference":payment.reference,
            "amount_minor":payment.amount_minor,"currency":"MZN","outcome":outcome}
