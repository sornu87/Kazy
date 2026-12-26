import hmac
import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import authenticate,get_user_model,password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction,IntegrityError
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view,permission_classes,authentication_classes,throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .models import Profile,Provider,Verification,OtpGate,OtpChallenge,AuthSession,RefreshCredential
from .security import keyed,digest,new_session,rotate,audit
from .sms import send_code,SmsUnavailable

PHONE=r"^(?:\+258)?[0-9]{9}$"
def norm(p):return p if p.startswith("+258") else "+258"+p
def data(s,req):
    serializer=s(data=req.data);serializer.is_valid(raise_exception=True);return serializer.validated_data
def result(msg,status=400):return Response({"detail":msg},status=status)
def user_data(u):
    p=u.profile
    provider=getattr(u,"provider",None)
    v=getattr(provider,"verification",None)
    return {"id":u.id,"name":u.first_name,"email":u.email,"phone":u.username,"role":p.role,"verified":p.phone_verified,"provider_id":provider.pk if provider else None,"verification_status":v.status if v else ("PENDING" if provider else None)}
class Begin(serializers.Serializer):
    phone=serializers.RegexField(PHONE)
    purpose=serializers.ChoiceField(choices=["register","login","recovery"])
    password=serializers.CharField(max_length=128,required=False,write_only=True)
class Verify(serializers.Serializer):
    challenge_id=serializers.UUIDField()
    code=serializers.RegexField(r"^[0-9]{6}$")
    name=serializers.CharField(max_length=100,required=False)
    email=serializers.EmailField(required=False,allow_blank=True,max_length=254)
    role=serializers.ChoiceField(choices=["client","provider"],required=False)
    consent=serializers.BooleanField(required=False)
    password=serializers.CharField(min_length=10,max_length=128,required=False,write_only=True)
class Refresh(serializers.Serializer):
    refresh=serializers.CharField(min_length=40,max_length=128,write_only=True)
class AuthThrottle(ScopedRateThrottle):
    def allow_request(self,request,view):
        view.throttle_scope="auth";return super().allow_request(request,view)

def issue(phone,purpose,deliver=True):
    now=timezone.now();code=f"{secrets.randbelow(1000000):06d}"
    with transaction.atomic():
        gate,_=OtpGate.objects.get_or_create(phone_key=keyed("phone:"+phone))
        gate=OtpGate.objects.select_for_update().get(pk=gate.pk)
        if gate.last_sent and now-gate.last_sent<timedelta(seconds=settings.KAZY_OTP_COOLDOWN):
            return result("Aguarde antes de pedir outro código.",429)
        if not gate.window_start or now-gate.window_start>=timedelta(hours=1):gate.window_start=now;gate.count=0
        if gate.count>=5:return result("Limite de códigos atingido. Tente mais tarde.",429)
        gate.last_sent=now;gate.count+=1;gate.save()
        OtpChallenge.objects.filter(phone=phone,purpose=purpose,used_at__isnull=True).update(used_at=now)
        challenge=OtpChallenge(phone=phone,purpose=purpose,expires_at=now+timedelta(minutes=5))
        challenge.digest=keyed(f"{challenge.id}:{code}");
        if not deliver:challenge.used_at=now
        challenge.save()
    try:
        if deliver: send_code(phone,code)
    except SmsUnavailable:
        OtpChallenge.objects.filter(pk=challenge.pk).update(used_at=timezone.now())
        return result("SMS temporariamente indisponível.",503)
    payload={"challenge_id":challenge.pk,"expires_in":300,"message":"Se elegível, receberá um código."}
    if deliver and settings.KAZY_DEV_OTP and settings.KAZY_SMS_BACKEND=="development":
        payload["development_code"]=code
    return Response(payload,status=202)

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def otp_request(request):
    d=data(Begin,request);p=norm(d["phone"]);purpose=d["purpose"]
    existing=get_user_model().objects.filter(username=p,is_active=True,profile__isnull=False).first()
    if purpose=="login":
        u=authenticate(username=p,password=d.get("password",""))
        if not u or not hasattr(u,"profile"):return result("Credenciais inválidas.",401)
        return issue(p,purpose)
    if purpose=="register":
        if not settings.KAZY_SIGNUP_ENABLED:return result("Registo indisponível.",403)
        return issue(p,purpose,deliver=not get_user_model().objects.filter(username=p).exists())
    return issue(p,purpose,deliver=bool(existing))

def consume(challenge,d,now):
    if challenge.used_at or challenge.expires_at<=now or challenge.attempts>=5:return False
    if not hmac.compare_digest(challenge.digest,keyed(f"{challenge.pk}:{d['code']}")):
        challenge.attempts+=1
        if challenge.attempts>=5:challenge.used_at=now
        challenge.save(update_fields=["attempts","used_at"]);return False
    challenge.used_at=now;challenge.save(update_fields=["used_at"]);return True

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def otp_verify(request):
    d=data(Verify,request);now=timezone.now()
    try:
        with transaction.atomic():
            c=OtpChallenge.objects.select_for_update().filter(pk=d["challenge_id"]).first()
            if not c:return result("Código inválido ou expirado.")
            # Validate required registration/recovery fields before consuming a valid OTP.
            if c.purpose in ["register","recovery"]:
                if "password" not in d:return result("Palavra-passe obrigatória.")
                try:password_validation.validate_password(d["password"])
                except DjangoValidationError as e:return result(" ".join(e.messages))
                if c.purpose=="register" and (not settings.KAZY_SIGNUP_ENABLED or not d.get("name") or not d.get("consent") or "role" not in d):return result("Nome, papel e consentimento obrigatórios.")
            if not consume(c,d,now):return result("Código inválido ou expirado.")
            u=get_user_model().objects.select_for_update().filter(username=c.phone).first()
            if c.purpose=="register":
                if u:return result("Não foi possível concluir o registo.",409)
                u=get_user_model().objects.create_user(username=c.phone,first_name=d["name"],email=d.get("email",""),password=d["password"])
                Profile.objects.create(user=u,role=d["role"],phone_verified=True,consent_version="v1",consent_at=now)
                if d["role"]=="provider":
                    p=Provider.objects.create(id="provider-"+secrets.token_hex(8),user=u,name=d["name"],description="Profissional em verificação",image="provider",thumb="provider",available=False)
                    Verification.objects.create(provider=p)
                audit("register",u,u)
            else:
                if not u or not u.is_active or not hasattr(u,"profile"):return result("Código inválido ou expirado.")
                u.profile.phone_verified=True;u.profile.save(update_fields=["phone_verified"])
                if c.purpose=="recovery":
                    u.set_password(d["password"]);u.save(update_fields=["password"])
                    AuthSession.objects.filter(user=u,revoked_at__isnull=True).update(revoked_at=now)
                    OtpChallenge.objects.filter(phone=u.username,used_at__isnull=True).update(used_at=now)
                    audit("password_recovered",u,u)
                    return Response({"detail":"Palavra-passe actualizada. Inicie sessão."})
            audit("login",u,u)
            return Response({**new_session(u),"user":user_data(u)},status=201 if c.purpose=="register" else 200)
    except IntegrityError:return result("Não foi possível concluir o pedido.",409)

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def refresh(request):
    raw=data(Refresh,request)["refresh"];now=timezone.now()
    with transaction.atomic():
        found=RefreshCredential.objects.filter(digest=digest(raw)).first()
        if not found:return result("Sessão inválida.",401)
        session=AuthSession.objects.select_for_update().get(pk=found.session_id)
        credential=RefreshCredential.objects.select_for_update().get(pk=found.pk)
        if credential.spent_at:
            session.revoked_at=now;session.save(update_fields=["revoked_at"]);audit("refresh_replay",session.user)
            return result("Sessão revogada.",401)
        if session.revoked_at or session.expires_at<=now or not session.user.is_active or not session.user.profile.phone_verified:return result("Sessão inválida.",401)
        return Response(rotate(session,credential))

@api_view(["POST"])
def logout(request):
    AuthSession.objects.filter(pk=request.auth.pk).update(revoked_at=timezone.now())
    audit("logout",request.user,request.user);return Response(status=204)

@api_view(["GET","PATCH"])
def me(request):
    if request.method=="PATCH":
        name=request.data.get("name")
        if not isinstance(name,str) or not name.strip() or len(name)>100:raise ValidationError("Nome inválido.")
        request.user.first_name=name.strip();request.user.save(update_fields=["first_name"]);audit("profile_updated",request.user,request.user)
    return Response(user_data(request.user))
