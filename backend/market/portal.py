"""Administrative APIs with explicit per-domain authorization; only local sandbox finance."""
import csv
from datetime import date, timedelta
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Count, Sum, Prefetch, Exists, OuterRef
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from .models import (Profile, Provider, Category, Booking, BookingEvent, Payment, Payout,
                     LedgerEntry, AuthSession, OtpChallenge, PortalEvent, Verification, VerificationDocument, PayoutApproval)
from . import finance as f
from .security import audit
from .notifications import notify

ACTIVE = ("REQUESTED", "CONFIRMED", "IN_PROGRESS")
BOOKING_STATES = (*ACTIVE, "COMPLETED", "CANCELLED", "DECLINED")
PAYMENT_STATES = ("PENDING", "SUCCEEDED", "FAILED", "REFUNDED")
PAYOUT_STATES = ("REQUESTED", "APPROVED", "REJECTED", "PAID", "FAILED")
VERIFY_STATES = ("PENDING", "SUBMITTED", "APPROVED", "REJECTED", "SUSPENDED")

def capabilities(user):
    if not user.is_active or getattr(getattr(user, "profile", None), "role", None) != "operations":
        raise PermissionDenied("Área reservada a operadores autorizados.")
    caps = {
        "operations": user.has_perm("market.manage_portal"),
        "verification": user.has_perm("market.review_verification"),
        "finance": user.has_perm("market.manage_finance") and f.enabled(),
    }
    if not any(caps.values()):
        raise PermissionDenied("Sem permissões de acesso ao portal.")
    return caps

def require(request, *keys):
    caps = capabilities(request.user)
    if keys and not any(caps[k] for k in keys):
        raise PermissionDenied("Permissão específica obrigatória.")
    return caps

def page(request, qs, serialize):
    try:
        n = int(request.query_params.get("page", "1"))
        size = int(request.query_params.get("size", "25"))
    except ValueError:
        raise ValidationError("Paginação inválida.")
    if not 1 <= n <= 100000 or not 1 <= size <= 100:
        raise ValidationError("Paginação inválida.")
    count = qs.count()
    return {"count": count, "page": n, "size": size, "results": [serialize(x) for x in qs[(n-1)*size:n*size]]}

def search(request, qs, *fields):
    q = request.query_params.get("q", "").strip()
    if len(q) > 100:
        raise ValidationError("Pesquisa demasiado longa.")
    if q:
        lookup = Q()
        for field in fields:
            lookup |= Q(**{field + "__icontains": q})
        qs = qs.filter(lookup)
    return qs

def status_filter(request, qs, choices, field="status"):
    status = request.query_params.get("status", "")
    if status:
        if status not in choices:
            raise ValidationError("Estado inválido.")
        qs = qs.filter(**{field:status})
    return qs

def reason(request):
    value = request.data.get("reason", "")
    if not isinstance(value, str) or not 3 <= len(value.strip()) <= 240:
        raise ValidationError("Indique um motivo de 3 a 240 caracteres.")
    return value.strip()

def event(request, action, target, why):
    PortalEvent.objects.create(actor=request.user, action=action, target=str(target), reason=why)

def customer_data(u):
    return {"id":u.pk,"name":u.first_name,"phone":u.username,"active":u.is_active,
            "verified":u.profile.phone_verified,"joined_at":u.date_joined,"bookings":u.booking_count}

def provider_data(p, reviewer=False):
    v = getattr(p, "verification", None)
    return {"id":p.pk,"name":p.name,"phone":p.user.username,"zone":p.zone,
            "available":p.available,"approved":p.approved,"active":p.user.is_active,
            "verified":p.user.profile.phone_verified,"verification":v.status if v else "PENDING",
            "reason":v.reason if v and reviewer else "", "categories":[{"id":c.pk,"name":c.name} for c in p.categories.all()],
            "documents":[d.kind for d in v.documents.all()] if v and reviewer else []}

def booking_data(b):
    return {"id":str(b.pk),"client":b.client.first_name,"provider":b.provider.name,
            "service":b.quote.service.name,"starts_at":b.starts_at,"ends_at":b.ends_at,
            "created_at":b.created_at,"status":b.status,"method":b.method,"amount_minor":b.quote.total_minor}

def payment_data(p):
    return {**f.payment_data(p),"booking_id":str(p.booking_id),"provider":p.booking.provider.name,
            "created_at":p.created_at}

def payout_data(p):
    return {**f.payout_data(p),"provider":p.provider.name,"provider_id":p.provider_id,"approved_by_me":p.approved_by_me}

@api_view(["GET"])
def session(request):
    caps = require(request)
    return Response({"name":request.user.first_name,"capabilities":caps,"sandbox":f.enabled()})

@api_view(["GET"])
def customers(request):
    require(request, "operations")
    qs = get_user_model().objects.filter(profile__role="client").select_related("profile").annotate(booking_count=Count("booking"))
    qs = search(request, qs, "first_name", "username")
    state = request.query_params.get("status","")
    if state not in ("","ACTIVE","SUSPENDED"):raise ValidationError("Estado inválido.")
    if state:qs=qs.filter(is_active=state=="ACTIVE")
    return Response(page(request, qs.order_by("-date_joined","pk"), customer_data))

@api_view(["POST"])
def customer_action(request, pk, decision):
    require(request, "operations")
    if decision not in ("suspend","reactivate"):raise ValidationError("Acção inválida.")
    why=reason(request)
    with transaction.atomic():
        u=get_object_or_404(get_user_model().objects.select_for_update(),pk=pk,profile__role="client")
        active=decision=="reactivate"
        if u.is_active==active:raise f.Conflict("O cliente já está neste estado.")
        if not active and Booking.objects.filter(client=u,status__in=ACTIVE).exists():
            raise f.Conflict("Resolva as reservas activas antes de suspender.")
        u.is_active=active;u.save(update_fields=["is_active"])
        # Revoke credentials and outstanding OTPs; reactivation never revives a session.
        now=timezone.now()
        AuthSession.objects.filter(user=u,revoked_at__isnull=True).update(revoked_at=now)
        OtpChallenge.objects.filter(phone=u.username,used_at__isnull=True).update(used_at=now)
        event(request,"customer_"+decision,u.pk,why)
        audit("customer_"+decision,u,request.user)
    return Response({"id":u.pk,"active":u.is_active})

@api_view(["GET"])
def providers(request):
    caps=require(request,"operations","verification")
    qs=Provider.objects.select_related("user__profile","verification").prefetch_related("categories")
    if caps["verification"]:qs=qs.prefetch_related(Prefetch("verification__documents",queryset=VerificationDocument.objects.only("kind","verification_id")))
    qs=search(request,qs,"name","user__username","zone")
    state=request.query_params.get("status","")
    if state:
        if state not in VERIFY_STATES:raise ValidationError("Estado inválido.")
        qs=qs.filter(Q(verification__status=state)|Q(verification__isnull=True)) if state=="PENDING" else qs.filter(verification__status=state)
    return Response(page(request,qs.order_by("name","pk"),lambda p:provider_data(p,caps["verification"])))

@api_view(["GET"])
def categories(request):
    require(request,"verification")
    return Response(list(Category.objects.filter(active=True).order_by("name").values("id","name")))

@api_view(["GET"])
def bookings(request):
    require(request,"operations")
    qs=Booking.objects.select_related("client","provider","quote__service")
    qs=search(request,qs,"client__first_name","provider__name","quote__service__name","id")
    qs=status_filter(request,qs,BOOKING_STATES)
    return Response(page(request,qs.order_by("-created_at","pk"),booking_data))

@api_view(["GET"])
def booking_detail(request,pk):
    caps=require(request,"operations")
    b=get_object_or_404(Booking.objects.select_related("client","provider","quote__service"),pk=pk)
    result={**booking_data(b),"events":list(b.events.order_by("created_at").values("status","created_at"))}
    result["admin_events"]=list(PortalEvent.objects.filter(target=str(b.pk)).order_by("created_at").values("action","reason","created_at"))
    if caps["finance"]:result["payments"]=[f.payment_data(p) for p in b.payments.order_by("-created_at")]
    return Response(result)

@api_view(["POST"])
def cancel_booking(request,pk):
    require(request,"operations")
    why=reason(request)
    with transaction.atomic():
        candidate=get_object_or_404(Booking,pk=pk)
        Provider.objects.select_for_update().get(pk=candidate.provider_id)
        b=Booking.objects.select_for_update().get(pk=pk)
        if b.status not in ("REQUESTED","CONFIRMED"):raise f.Conflict("Só reservas pendentes ou confirmadas podem ser canceladas.")
        b.status="CANCELLED";b.save(update_fields=["status"])
        f.on_booking_transition(b,"CANCELLED")
        BookingEvent.objects.create(booking=b,actor=request.user,status="CANCELLED")
        event(request,"booking_cancelled",b.pk,why)
        notify(b.client_id,"booking_updated",b.pk)
        notify(b.provider.user_id,"booking_updated",b.pk)
    return Response(booking_data(b))

@api_view(["GET"])
def payments(request):
    require(request,"finance")
    qs=Payment.objects.select_related("booking__provider")
    qs=status_filter(request,search(request,qs,"reference","booking__provider__name","booking_id"),PAYMENT_STATES)
    return Response(page(request,qs.order_by("-created_at","pk"),payment_data))

@api_view(["GET"])
def payouts(request):
    require(request,"finance")
    qs=Payout.objects.select_related("provider").annotate(approved_by_me=Exists(PayoutApproval.objects.filter(payout_id=OuterRef("pk"),actor=request.user)))
    qs=status_filter(request,search(request,qs,"reference","provider__name"),PAYOUT_STATES)
    return Response(page(request,qs.order_by("-created_at","pk"),payout_data))

def period(request):
    today=timezone.localdate()
    try:
        start=date.fromisoformat(request.query_params.get("from",str(today-timedelta(days=29))))
        end=date.fromisoformat(request.query_params.get("to",str(today)))
    except ValueError:raise ValidationError("Datas inválidas; use YYYY-MM-DD.")
    if start>end or (end-start).days>365 or end>today:raise ValidationError("Período inválido (máximo 366 dias, sem datas futuras).")
    return start,end

def money(qs):return qs.aggregate(n=Sum("amount_minor"))["n"] or 0

def report_data(request):
    caps=require(request);start,end=period(request)
    result={"from":start,"to":end,"currency":"MZN","sandbox":f.enabled()}
    if caps["operations"]:
        b=Booking.objects.filter(created_at__date__range=(start,end))
        result["operations"]={"clients":get_user_model().objects.filter(profile__role="client",is_active=True).count(),
            "providers":Provider.objects.filter(approved=True,user__is_active=True).count(),
            "bookings_by_status":dict(b.values("status").annotate(n=Count("pk")).values_list("status","n")),
            "daily_bookings":list(b.annotate(day=TruncDate("created_at")).values("day").annotate(count=Count("pk")).order_by("day"))}
    if caps["verification"]:
        result["verification"]={"pending":Verification.objects.filter(status="SUBMITTED").count()}
    if caps["finance"]:
        entries=LedgerEntry.objects.filter(journal__created_at__date__range=(start,end))
        result["finance"]={"captured_minor":money(entries.filter(account="ESCROW",journal__kind="CAPTURE")),
            "refunded_minor":-money(entries.filter(account="ESCROW",journal__kind="REFUND")),
            "commission_minor":money(entries.filter(account="COMMISSION")),
            "paid_out_minor":money(entries.filter(account="CLEARING",journal__kind="PAYOUT")),
            "available_minor":money(LedgerEntry.objects.filter(account="AVAILABLE")),
            "held_minor":money(LedgerEntry.objects.filter(account="HELD")),
            "pending_payouts":Payout.objects.filter(status__in=["REQUESTED","APPROVED"]).count(),
            "unreconciled":Payment.objects.filter(status="SUCCEEDED",reconciled=False).count()+Payout.objects.filter(status__in=["PAID","FAILED"],reconciled=False).count()}
    return result

@api_view(["GET"])
def report(request):
    data=report_data(request)
    if request.query_params.get("download")!="csv":return Response(data)
    # Aggregate values only: no user-provided names, strings or formula injection.
    res=HttpResponse(content_type="text/csv; charset=utf-8")
    res["Content-Disposition"]="attachment; filename=kazy-report.csv"
    w=csv.writer(res);w.writerow(["period_from","period_to","metric","value"])
    def row(key,value):w.writerow([data["from"],data["to"],key,value])
    for section in ("operations","verification","finance"):
        for k,v in data.get(section,{}).items():
            if isinstance(v,dict):
                for state,n in v.items():
                    if state in BOOKING_STATES:row(k+"_"+state,n)
            elif isinstance(v,list):
                for item in v:row("bookings_"+str(item["day"]),item["count"])
            else:row(k,v)
    return res

@api_view(["GET"])
def audit_events(request):
    require(request,"operations")
    qs=PortalEvent.objects.select_related("actor").order_by("-created_at","pk")
    return Response(page(request,qs,lambda e:{"action":e.action,"target":e.target,"reason":e.reason,"actor":e.actor.first_name,"created_at":e.created_at}))
