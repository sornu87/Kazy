"""Opaque bearer tokens: only digests are stored; refresh rotation and revocation."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from .models import AuthSession, RefreshCredential, IdentityEvent

def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()

def keyed(raw):
    return hmac.new(settings.SECRET_KEY.encode(),raw.encode(),hashlib.sha256).hexdigest()

def audit(action,user=None,actor=None):
    IdentityEvent.objects.create(action=action,user=user,actor=actor)

def new_session(user):
    now=timezone.now()
    access=secrets.token_urlsafe(40)
    refresh=secrets.token_urlsafe(48)
    session=AuthSession.objects.create(user=user,access_digest=digest(access),access_expires=now+timedelta(minutes=15),expires_at=now+timedelta(days=7))
    RefreshCredential.objects.create(session=session,digest=digest(refresh))
    return {"access":access,"refresh":refresh,"expires_in":900}

def rotate(session,credential):
    now=timezone.now()
    credential.spent_at=now;credential.save(update_fields=["spent_at"])
    access=secrets.token_urlsafe(40);refresh=secrets.token_urlsafe(48)
    session.access_digest=digest(access);session.access_expires=min(now+timedelta(minutes=15),session.expires_at)
    session.save(update_fields=["access_digest","access_expires"])
    RefreshCredential.objects.create(session=session,digest=digest(refresh))
    return {"access":access,"refresh":refresh,"expires_in":max(0,int((session.access_expires-now).total_seconds()))}

class BearerAuthentication(BaseAuthentication):
    def authenticate(self,request):
        parts=get_authorization_header(request).split()
        if not parts:return None
        if len(parts)!=2 or parts[0].lower()!=b"bearer" or len(parts[1])>128:
            raise AuthenticationFailed("Credenciais inválidas.")
        try: raw=parts[1].decode("ascii")
        except UnicodeDecodeError: raise AuthenticationFailed("Credenciais inválidas.")
        now=timezone.now()
        session=AuthSession.objects.select_related("user__profile").filter(access_digest=digest(raw),revoked_at__isnull=True,access_expires__gt=now,expires_at__gt=now,user__is_active=True,user__profile__phone_verified=True).first()
        if not session:raise AuthenticationFailed("Sessão inválida ou expirada.")
        return session.user,session
    def authenticate_header(self,request):return "Bearer"
