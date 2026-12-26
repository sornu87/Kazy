from datetime import timedelta, datetime
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from . import finance as f
from .notifications import notify
from .models import Profile, Category, Service, Provider, Address, Quote, Booking, BookingEvent, Message
from .serializers import QuoteInput, BookingInput, AddressSerializer, MessageInput

ACTIVE=["REQUESTED","CONFIRMED","IN_PROGRESS"]
TRANSITIONS={"accept":("REQUESTED","CONFIRMED"),"decline":("REQUESTED","DECLINED"),"start":("CONFIRMED","IN_PROGRESS"),"complete":("IN_PROGRESS","COMPLETED")}
def fail(message, status=409): return Response({"detail":message},status=status)
def payload(serializer, request):
    obj=serializer(data=request.data); obj.is_valid(raise_exception=True); return obj.validated_data
def role(user):
    return getattr(getattr(user,"profile",None),"role",None)
def require(user, expected):
    if role(user)!=expected: raise PermissionDenied("Papel não autorizado.")
@api_view(["GET","POST"])
def addresses(request):
    require(request.user,"client")
    if request.method=="POST":
        s=AddressSerializer(data=request.data);s.is_valid(raise_exception=True);s.save(owner=request.user);return Response(s.data,status=201)
    return Response(AddressSerializer(Address.objects.filter(owner=request.user).order_by("id")[:100],many=True).data)
def service_data(s): return {"id":s.id,"category":s.category_id,"name":s.name,"rate":s.rate_minor//100,"rate_minor":s.rate_minor}
@api_view(["GET"])
def categories(request):
    out=[]
    for c in Category.objects.filter(active=True).prefetch_related("services").order_by("id"):
        sv=[s for s in c.services.all() if s.active]
        prim=next((s for s in sv if s.primary),None)
        if prim: out.append({"id":c.id,"name":c.name,"image":c.image,"service":prim.name,"serviceId":prim.id,"rate":prim.rate_minor//100,"services":[service_data(s) for s in sv]})
    return Response(out)
@api_view(["GET"])
def services(request):
    qs=Service.objects.filter(active=True,category__active=True)
    if request.query_params.get("category"): qs=qs.filter(category_id=request.query_params["category"])
    return Response([service_data(s) for s in qs.order_by("id")[:100]])
def provider_data(p):
    return {"id":p.id,"name":p.name,"description":p.description,"image":p.image,"thumb":p.thumb,"zone":p.zone,"rating":str(p.rating),"experience":p.experience,"reviews":p.reviews,"available":p.available}
@api_view(["GET"])
def providers(request):
    qs=Provider.objects.filter(approved=True,user__is_active=True,user__profile__phone_verified=True)
    if request.query_params.get("category"): qs=qs.filter(categories__id=request.query_params["category"],categories__active=True)
    return Response([provider_data(p) for p in qs.order_by("id")[:100]])
@api_view(["GET"])
def provider_detail(request,pk):
    return Response(provider_data(get_object_or_404(Provider,pk=pk,approved=True,user__is_active=True,user__profile__phone_verified=True)))
@api_view(["GET"])
def my_provider(request): require(request.user,"provider"); p=get_object_or_404(Provider,user=request.user); return Response({"description":p.description,"categories":[{"id":c.pk,"name":c.name} for c in p.categories.order_by("id")]})
@api_view(["GET","PATCH"])
def availability(request):
    require(request.user,"provider")
    p=get_object_or_404(Provider,user=request.user)
    if request.method=="PATCH":
        if type(request.data.get("available")) is not bool: raise ValidationError("Disponibilidade inválida.")
        with transaction.atomic():
            p=Provider.objects.select_for_update().get(pk=p.pk)
            if request.data["available"] and not p.approved: raise PermissionDenied("Verificação obrigatória.")
            p.available=request.data["available"];p.save(update_fields=["available"])
    return Response({"available":p.available})
@api_view(["POST"])
def quotes(request):
    require(request.user,"client")
    d=payload(QuoteInput,request)
    s=get_object_or_404(Service,pk=d["service"],active=True,category__active=True)
    p=get_object_or_404(Provider,pk=d["provider"],approved=True,available=True,user__is_active=True,user__profile__phone_verified=True,categories=s.category)
    q=Quote.objects.create(client=request.user,service=s,provider=p,hours=d["hours"],rate_minor=s.rate_minor,total_minor=s.rate_minor*d["hours"],expires_at=timezone.now()+timedelta(minutes=15))
    return Response({"id":q.id,"currency":"MZN","rateMinor":q.rate_minor,"totalMinor":q.total_minor,"hours":q.hours,"expires_at":q.expires_at},status=201)
def scoped(user):
    return Booking.objects.filter(Q(client=user)|Q(provider__user=user)).select_related("client","provider__user","quote__service__category")
def booking_data(b,user):
    assigned=b.provider.user_id==user.id
    local=timezone.localtime(b.starts_at)
    payment=f.payment_for(b) if b.method in ("mpesa","emola") else None
    return {"id":str(b.id),"service":b.quote.service.name,"provider_id":b.provider_id,"professional":b.provider.name,"customer":b.client.first_name if not assigned or b.status!="REQUESTED" else "Cliente Kazy","date":local.date().isoformat(),"time":local.strftime("%H:%M"),"address":"" if assigned and b.status in ["REQUESTED","DECLINED","CANCELLED"] else b.address,"notes":"" if assigned and b.status in ["REQUESTED","DECLINED","CANCELLED"] else b.notes,"status":b.status,"method":b.method,"photo":b.quote.service.category.image,"quote":{"currency":"MZN","totalMinor":b.quote.total_minor,"rateMinor":b.quote.rate_minor,"hours":b.quote.hours},"paymentStatus":payment.status if payment else ("SIMULATED" if b.method=="mock" else "PENDING_CASH"),"payment":f.payment_data(payment) if payment else None}
@api_view(["GET","POST"])
def bookings(request):
    if request.method=="GET":
        return Response([booking_data(b,request.user) for b in scoped(request.user).order_by("-created_at")[:100]])
    require(request.user,"client")
    d=payload(BookingInput,request)
    key=request.headers.get("Idempotency-Key","")
    if not key or len(key)>100: raise ValidationError("Idempotency-Key obrigatória (até 100 caracteres).")
    start=timezone.make_aware(datetime.combine(d["date"],d["time"]))
    if d["time"].minute or d["time"].second or d["time"].microsecond or not 8<=d["time"].hour<=16: raise ValidationError("Horário inválido.")
    addr=get_object_or_404(Address,pk=d["address_id"],owner=request.user)
    with transaction.atomic():
        # Lock client and provider, in that order, before checking idempotency and overlap.
        locked_client=get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not locked_client.is_active:raise PermissionDenied("Conta suspensa.")
        existing=Booking.objects.filter(client=request.user,idempotency_key=key).first()
        if existing:
            if (existing.quote_id,existing.address,existing.starts_at,existing.notes,existing.method)!=(d["quote_id"],addr.text,start,d["notes"],d["method"]): return fail("Chave reutilizada com dados diferentes.")
            return Response(booking_data(existing,request.user))
        q=get_object_or_404(Quote,pk=d["quote_id"],client=request.user)
        p=Provider.objects.select_for_update().get(pk=q.provider_id)
        end=start+timedelta(hours=q.hours)
        if q.expires_at<=timezone.now() or hasattr(q,"booking"): return fail("Cotação expirada ou já usada.")
        if start<=timezone.now() or timezone.localtime(end).hour>18 or timezone.localtime(end).date()!=d["date"]: return fail("Horário indisponível.")
        if not p.approved or not p.available or not p.user.is_active or not p.user.profile.phone_verified or not q.service.active or not p.categories.filter(pk=q.service.category_id,active=True).exists(): return fail("Profissional ou serviço indisponível.")
        if Booking.objects.filter(provider=p,status__in=ACTIVE,starts_at__lt=end,ends_at__gt=start).exists(): return fail("Horário já reservado.")
        b=Booking.objects.create(client=request.user,provider=p,quote=q,address=addr.text,notes=d["notes"],starts_at=start,ends_at=end,method=d["method"],idempotency_key=key)
        BookingEvent.objects.create(booking=b,actor=request.user,status=b.status)
        if b.method in ("mpesa","emola"):f.start_payment(b)
        notify(p.user_id,"booking_requested",b.pk)
        return Response(booking_data(b,request.user),status=201)
@api_view(["GET"])
def booking_detail(request,pk):
    return Response(booking_data(get_object_or_404(scoped(request.user),pk=pk),request.user))
@api_view(["POST"])
def action(request,pk,operation):
    if operation not in [*TRANSITIONS,"cancel"]: return fail("Acção desconhecida.",404)
    with transaction.atomic():
        candidate=get_object_or_404(scoped(request.user),pk=pk)
        p=Provider.objects.select_for_update().get(pk=candidate.provider_id)
        b=Booking.objects.select_for_update().get(pk=pk)
        if operation=="cancel":
            if b.client_id!=request.user.id: raise PermissionDenied()
            if b.status not in ["REQUESTED","CONFIRMED"]: return fail("Estado inválido.")
            target="CANCELLED"
        else:
            if p.user_id!=request.user.id or not p.approved: raise PermissionDenied()
            source,target=TRANSITIONS[operation]
            if b.status!=source: return fail("Estado inválido.")
        b.status=target;b.save(update_fields=["status"])
        f.on_booking_transition(b,target)
        BookingEvent.objects.create(booking=b,actor=request.user,status=target)
        notify(b.client_id if request.user.pk==p.user_id else p.user_id,"booking_updated",b.pk)
        return Response(booking_data(b,request.user))
@api_view(["GET","POST"])
def messages(request,pk):
    b=get_object_or_404(scoped(request.user),pk=pk)
    if b.status not in ["CONFIRMED","IN_PROGRESS","COMPLETED"]: raise PermissionDenied("Mensagens após confirmação.")
    if request.method=="POST":
        s=MessageInput(data=request.data);s.is_valid(raise_exception=True)
        with transaction.atomic():
            m=s.save(booking=b,sender=request.user)
            notify(b.provider.user_id if b.client_id==request.user.pk else b.client_id,"message_received",b.pk)
        return Response({"id":m.id,"body":m.body,"sender":m.sender_id,"created_at":m.created_at},status=201)
    return Response(list(Message.objects.filter(booking=b).order_by("-id").values("id","body","sender","created_at")[:100])[::-1])
