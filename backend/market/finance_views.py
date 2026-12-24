from django.db import transaction,IntegrityError
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view,authentication_classes,permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied,ValidationError
from rest_framework import serializers
from .models import Booking,Provider,Payment,Payout,LedgerEntry,ReconciliationRun
from . import finance as f
from .gateways import GATEWAYS,callback,signature

def require_role(user,role):
    if getattr(getattr(user,"profile",None),"role",None)!=role:raise PermissionDenied()
def operator(user):
    require_role(user,"operations")
    if not user.has_perm("market.manage_finance"):raise PermissionDenied("Permissão financeira obrigatória.")
def provider(user):
    require_role(user,"provider")
    return get_object_or_404(Provider,user=user)
def key(request):
    k=request.headers.get("Idempotency-Key","")
    if not k or len(k)>100:raise ValidationError("Idempotency-Key obrigatória.")
    return k
class PayoutInput(serializers.Serializer):
    amount_minor=serializers.IntegerField(min_value=1,max_value=1000000000)
    gateway=serializers.ChoiceField(choices=GATEWAYS)
def outcome(request):
    value=request.data.get("outcome")
    if value not in ("SUCCESS","FAILED"):raise ValidationError("Resultado SUCCESS ou FAILED obrigatório.")
    return value

@api_view(["GET","POST"])
def booking_payments(request,pk):
    f.require_sandbox();require_role(request.user,"client")
    with transaction.atomic():
        candidate=get_object_or_404(Booking,pk=pk,client=request.user)
        Provider.objects.select_for_update().get(pk=candidate.provider_id)
        b=Booking.objects.select_for_update().get(pk=pk)
        if request.method=="GET":return Response([f.payment_data(p) for p in b.payments.order_by("-created_at")[:100]])
        p=f.start_payment(b);return Response(f.payment_data(p),status=201)

@api_view(["POST"])
def simulate_payment(request,pk):
    f.require_sandbox();require_role(request.user,"client")
    p=get_object_or_404(Payment,pk=pk,booking__client=request.user)
    result=outcome(request)
    body=callback(p,result)
    return Response(f.payment_data(f.apply_event(p.gateway,body,signature(p.gateway,body),make_statement=True,actor=request.user)))

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def sandbox_webhook(request,gateway):
    f.require_sandbox()
    if not isinstance(request.data,dict):raise ValidationError("JSON object obrigatório.")
    try:return Response(f.payment_data(f.apply_event(gateway,dict(request.data),request.headers.get("X-Kazy-Sandbox-Signature",""))))
    except IntegrityError:raise f.Conflict("Evento concorrente ou reutilizado.")

@api_view(["GET"])
def wallet(request):
    f.require_sandbox();p=provider(request.user)
    entries=LedgerEntry.objects.filter(provider=p).select_related("journal").order_by("-journal__created_at","-id")[:100]
    return Response({"currency":"MZN","available_minor":f.balance(p,"AVAILABLE"),"held_minor":f.balance(p,"HELD"),
        "entries":[{"id":e.pk,"reference":e.journal.reference,"kind":e.journal.kind,"account":e.account,"amount_minor":e.amount_minor,"created_at":e.journal.created_at} for e in entries],
        "payouts":[f.payout_data(x) for x in Payout.objects.filter(provider=p).order_by("-created_at")[:50]]})

@api_view(["GET","POST"])
def payouts(request):
    f.require_sandbox();p=provider(request.user)
    if request.method=="GET":return Response([f.payout_data(x) for x in Payout.objects.filter(provider=p).order_by("-created_at")[:100]])
    s=PayoutInput(data=request.data);s.is_valid(raise_exception=True)
    return Response(f.payout_data(f.request_payout(p,s.validated_data["amount_minor"],s.validated_data["gateway"],key(request),request.user)),status=201)

@api_view(["GET"])
def finance_queue(request):
    f.require_sandbox();operator(request.user)
    return Response([f.payout_data(x) for x in Payout.objects.filter(status__in=["REQUESTED","APPROVED"]).order_by("created_at")[:100]])

@api_view(["POST"])
def payout_action(request,pk,decision):
    f.require_sandbox();operator(request.user)
    if decision not in ("approve","reject","dispatch"):raise ValidationError("Acção inválida.")
    return Response(f.payout_data(f.process_payout(pk,decision,request.user,outcome(request) if decision=="dispatch" else None)))

@api_view(["GET","POST"])
def reconciliation(request):
    f.require_sandbox();operator(request.user)
    def data(r):return {"id":r.pk,"matched":r.matched,"discrepancies":r.discrepancies,"created_at":r.created_at}
    if request.method=="POST":return Response(data(f.reconcile(request.user)),status=201)
    return Response([data(r) for r in ReconciliationRun.objects.order_by("-created_at")[:20]])
