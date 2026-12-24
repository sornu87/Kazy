"""Financial service layer. All mutations occur inside transactions with provider locks."""
import hashlib
import hmac
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied,ValidationError,APIException
from .models import Booking,Provider,Payment,GatewayEvent,StatementEntry,Journal,LedgerEntry,Payout,PayoutApproval,ReconciliationRun,FinanceAudit
from .notifications import notify
from .gateways import GATEWAYS,reference,canonical,signature,callback

class Conflict(APIException):
    status_code=409;default_detail="Conflito financeiro."
def enabled():
    return (settings.DEBUG or settings.KAZY_STAGING) and settings.KAZY_FINANCE_SANDBOX
def require_sandbox():
    if not enabled():raise PermissionDenied("Sandbox financeiro desactivado.")
def audit(action,ref,actor=None):
    FinanceAudit.objects.create(action=action,reference=ref,actor=actor)
def post(ref,kind,entries):
    """Credit-positive convention; atomically post a balanced, immutable journal."""
    rows=[(a,p,n) for a,p,n in entries if n]
    if len(rows)<2 or sum(n for _,_,n in rows)!=0:raise ValueError("Unbalanced journal")
    if Journal.objects.filter(reference=ref).exists():raise Conflict("Lançamento já efectuado.")
    j=Journal.objects.create(reference=ref,kind=kind)
    LedgerEntry.objects.bulk_create([LedgerEntry(journal=j,account=a,provider=p,amount_minor=n) for a,p,n in rows])
    return j
def balance(provider,account):
    return LedgerEntry.objects.filter(provider=provider,account=account).aggregate(n=Sum("amount_minor"))["n"] or 0
def payment_data(p):
    return {"id":str(p.id),"gateway":p.gateway,"reference":p.reference,"amount_minor":p.amount_minor,"commission_bps":p.commission_bps,"fee_minor":p.fee_minor,"net_minor":p.amount_minor-p.fee_minor,"currency":"MZN","status":p.status,"reconciled":p.reconciled,"released":p.released}
def payment_for(b):return b.payments.order_by("-created_at","-id").first()
def start_payment(b):
    require_sandbox()
    if b.status!="REQUESTED" or b.method not in GATEWAYS:raise Conflict("Reserva não elegível para pagamento.")
    last=payment_for(b)
    if last and last.status in ("PENDING","SUCCEEDED"):return last
    total=b.quote.total_minor
    if total<=0:raise ValidationError("Montante inválido.")
    bps=settings.KAZY_COMMISSION_BPS
    # Integer round-half-up; contract frozen for this attempt.
    fee=(total*bps+5000)//10000
    p=Payment.objects.create(booking=b,gateway=b.method,reference=reference(b.method,"C2B"),amount_minor=total,commission_bps=bps,fee_minor=fee)
    audit("payment_created",p.reference,b.client)
    return p
def statement(ref,gateway,kind,amount,outcome):
    s,created=StatementEntry.objects.get_or_create(reference=ref,defaults={"gateway":gateway,"kind":kind,"amount_minor":amount,"outcome":outcome})
    if not created and (s.gateway,s.kind,s.amount_minor,s.outcome)!=(gateway,kind,amount,outcome):raise Conflict("Extracto incompatível.")
    return s
def statement_matches(ref,gateway,kind,amount,outcome="SUCCESS"):
    return StatementEntry.objects.filter(reference=ref,gateway=gateway,kind=kind,amount_minor=amount,outcome=outcome).exists()
def journal_matches(ref,kind,expected):
    j=Journal.objects.filter(reference=ref,kind=kind).first()
    if not j:return False
    actual=sorted((e.account,e.provider_id or "",e.amount_minor) for e in j.entries.all())
    return actual==sorted((a,p.pk if p else "",n) for a,p,n in expected if n)
def release(p,b):
    if p.status=="SUCCEEDED" and p.reconciled and not p.released and b.status=="COMPLETED":
        post("release:"+p.reference,"RELEASE",[("ESCROW",None,-p.amount_minor),("AVAILABLE",b.provider,p.amount_minor-p.fee_minor),("COMMISSION",None,p.fee_minor)])
        p.released=True;p.save(update_fields=["released"]);audit("commission_and_credit",p.reference)
def match_payment(p,b):
    if p.status=="SUCCEEDED":
        match=statement_matches(p.reference,p.gateway,"C2B",p.amount_minor) and journal_matches("capture:"+p.reference,"CAPTURE",[("CLEARING",None,-p.amount_minor),("ESCROW",None,p.amount_minor)])
        if p.released:match=match and journal_matches("release:"+p.reference,"RELEASE",[("ESCROW",None,-p.amount_minor),("AVAILABLE",b.provider,p.amount_minor-p.fee_minor),("COMMISSION",None,p.fee_minor)])
        p.reconciled=match;p.save(update_fields=["reconciled"])
        if match:release(p,b)
        return match
    if p.status=="FAILED":
        match=statement_matches(p.reference,p.gateway,"C2B",p.amount_minor,"FAILED")
        p.reconciled=match;p.save(update_fields=["reconciled"]);return match
    if p.status=="REFUNDED":
        match=(statement_matches(p.reference,p.gateway,"C2B",p.amount_minor) and statement_matches("refund:"+p.reference,p.gateway,"REFUND",p.amount_minor)
            and journal_matches("capture:"+p.reference,"CAPTURE",[("CLEARING",None,-p.amount_minor),("ESCROW",None,p.amount_minor)])
            and journal_matches("refund:"+p.reference,"REFUND",[("ESCROW",None,-p.amount_minor),("CLEARING",None,p.amount_minor)]))
        p.reconciled=match;p.save(update_fields=["reconciled"]);return match
    return False
def refund(p):
    if p.status!="SUCCEEDED" or p.released:return
    # Local reversal only. No real requests; do not refund unconfirmed receipt.
    if not p.reconciled:return
    ref="refund:"+p.reference
    statement(ref,p.gateway,"REFUND",p.amount_minor,"SUCCESS")
    post(ref,"REFUND",[("ESCROW",None,-p.amount_minor),("CLEARING",None,p.amount_minor)])
    p.status="REFUNDED";p.save(update_fields=["status"]);audit("sandbox_refund",p.reference);notify(p.booking.client_id,"payment_updated",p.booking_id)
def locked_payment(reference_value):
    candidate=get_object_or_404(Payment,reference=reference_value)
    Provider.objects.select_for_update().get(pk=candidate.booking.provider_id)
    b=Booking.objects.select_for_update().select_related("quote","provider").get(pk=candidate.booking_id)
    p=Payment.objects.select_for_update().get(pk=candidate.pk)
    return p,b
@transaction.atomic
def apply_event(gateway,body,sig,make_statement=False,actor=None):
    require_sandbox()
    if gateway not in GATEWAYS or not isinstance(sig,str) or not hmac.compare_digest(signature(gateway,body),sig):raise PermissionDenied("Assinatura inválida.")
    if set(body)!={"event_id","reference","amount_minor","currency","outcome"} or not isinstance(body["reference"],str) or len(body["reference"])>80 or not isinstance(body["event_id"],str) or not 0<len(body["event_id"])<=100 or type(body["amount_minor"]) is not int or body["currency"]!="MZN" or body["outcome"] not in ("SUCCESS","FAILED"):
        raise ValidationError("Evento inválido.")
    p,b=locked_payment(body["reference"])
    if p.gateway!=gateway or p.amount_minor!=body["amount_minor"]:raise Conflict("Montante/referência incompatível.")
    fp=hashlib.sha256(canonical(body)).hexdigest()
    existing=GatewayEvent.objects.filter(pk=body["event_id"]).first()
    if existing:
        if existing.fingerprint!=fp or existing.payment_id!=p.pk:raise Conflict("Evento reutilizado.")
        return p
    if p.status!="PENDING":raise Conflict("Pagamento já finalizado.")
    if make_statement:statement(p.reference,p.gateway,"C2B",p.amount_minor,body["outcome"])
    GatewayEvent.objects.create(event_id=body["event_id"],payment=p,fingerprint=fp)
    p.status="SUCCEEDED" if body["outcome"]=="SUCCESS" else "FAILED"
    if p.status=="SUCCEEDED":post("capture:"+p.reference,"CAPTURE",[("CLEARING",None,-p.amount_minor),("ESCROW",None,p.amount_minor)])
    p.save(update_fields=["status"])
    match_payment(p,b)
    if b.status in ("CANCELLED","DECLINED"):refund(p)
    audit("payment_"+p.status.lower(),p.reference,actor)
    notify(b.client_id,"payment_updated",b.pk)
    return p
def on_booking_transition(b,target):
    if b.method not in GATEWAYS:return
    require_sandbox()
    p=payment_for(b)
    if target in ("CONFIRMED","IN_PROGRESS","COMPLETED") and (not p or p.status!="SUCCEEDED" or not p.reconciled):raise Conflict("Pagamento ainda não confirmado e conciliado.")
    if target=="COMPLETED":release(p,b)
    if target in ("CANCELLED","DECLINED") and p:refund(p)
def check_discrepancies(p):
    if Payment.objects.filter(booking__provider=p,released=True,reconciled=False).exists() or Payout.objects.filter(provider=p,status__in=["PAID","FAILED"],reconciled=False).exists():raise Conflict("Divergência financeira pendente.")
def payout_data(p):
    return {"id":str(p.id),"gateway":p.gateway,"reference":p.reference,"amount_minor":p.amount_minor,"status":p.status,"approvals":p.approvals.count(),"reconciled":p.reconciled,"created_at":p.created_at}
@transaction.atomic
def request_payout(provider,amount,gateway,key,actor):
    require_sandbox()
    p=Provider.objects.select_for_update().get(pk=provider.pk)
    found=Payout.objects.filter(provider=p,idempotency_key=key).first()
    if found:
        if (found.amount_minor,found.gateway)!=(amount,gateway):raise Conflict("Chave reutilizada.")
        return found
    if not p.approved or not p.user.is_active or not p.user.profile.phone_verified:raise PermissionDenied("Profissional não verificado.")
    check_discrepancies(p)
    if amount<=0 or amount>balance(p,"AVAILABLE"):raise Conflict("Saldo indisponível.")
    payout=Payout.objects.create(provider=p,gateway=gateway,amount_minor=amount,reference=reference(gateway,"B2C"),idempotency_key=key)
    post("hold:"+payout.reference,"HOLD",[("AVAILABLE",p,-amount),("HELD",p,amount)])
    audit("payout_requested",payout.reference,actor);notify(p.user_id,"payout_updated",payout.pk)
    return payout
@transaction.atomic
def process_payout(pk,decision,actor,outcome=None):
    require_sandbox()
    candidate=get_object_or_404(Payout,pk=pk)
    p=Provider.objects.select_for_update().get(pk=candidate.provider_id)
    x=Payout.objects.select_for_update().get(pk=pk)
    before=x.status
    if decision=="approve":
        if x.status not in ("REQUESTED","APPROVED") or not p.approved:raise Conflict("Levantamento não elegível.")
        _,created=PayoutApproval.objects.get_or_create(payout=x,actor=actor)
        if created:audit("payout_approved",x.reference,actor)
        if x.approvals.count()>=2:x.status="APPROVED";x.save(update_fields=["status"])
    elif decision=="reject":
        if x.status not in ("REQUESTED","APPROVED"):raise Conflict("Estado inválido.")
        post("reject:"+x.reference,"UNHOLD",[("HELD",p,-x.amount_minor),("AVAILABLE",p,x.amount_minor)])
        x.status="REJECTED";x.save(update_fields=["status"]);audit("payout_rejected",x.reference,actor)
    elif decision=="dispatch":
        if x.status in ("PAID","FAILED"):
            if x.status==("PAID" if outcome=="SUCCESS" else "FAILED"):return x
            raise Conflict("Resultado incompatível.")
        if x.status!="APPROVED" or x.approvals.count()<2 or not p.approved:raise Conflict("Duas aprovações distintas e perfil aprovado obrigatórios.")
        check_discrepancies(p)
        if not p.user.is_active or not p.user.profile.phone_verified:raise PermissionDenied("Profissional não verificado.")
        if balance(p,"HELD")<x.amount_minor:raise Conflict("Bloqueio de saldo inconsistente.")
        statement(x.reference,x.gateway,"B2C",x.amount_minor,outcome)
        if outcome=="SUCCESS":
            post("payout:"+x.reference,"PAYOUT",[("HELD",p,-x.amount_minor),("CLEARING",None,x.amount_minor)])
            x.status="PAID"
        else:
            post("payout:"+x.reference,"UNHOLD",[("HELD",p,-x.amount_minor),("AVAILABLE",p,x.amount_minor)])
            x.status="FAILED"
        x.reconciled=True;x.save(update_fields=["status","reconciled"]);audit("payout_"+x.status.lower(),x.reference,actor)
    if x.status!=before:notify(p.user_id,"payout_updated",x.pk)
    return x
def reconcile(actor=None):
    """Compare gateway statement and journal values; discrepancies stay visible, never silently adjusted."""
    require_sandbox()
    errors=[];matched=0;seen=set()
    for ref in Payment.objects.values_list("reference",flat=True).iterator():
        with transaction.atomic():
            p,b=locked_payment(ref)
            if p.status=="PENDING" and not StatementEntry.objects.filter(reference=ref).exists():continue
            ok=match_payment(p,b)
            if ok and b.status in ("CANCELLED","DECLINED"):refund(p)
            seen.add(ref)
            if p.status=="REFUNDED":seen.add("refund:"+ref)
            if ok:matched+=1
            else:errors.append({"reference":ref,"reason":"PAYMENT_STATEMENT_OR_JOURNAL_MISMATCH"})
    for pk in Payout.objects.values_list("pk",flat=True).iterator():
        with transaction.atomic():
            candidate=Payout.objects.get(pk=pk);provider=Provider.objects.select_for_update().get(pk=candidate.provider_id);x=Payout.objects.select_for_update().get(pk=pk)
            if x.status not in ("PAID","FAILED"):
                continue
            seen.add(x.reference)
            success=x.status=="PAID"
            ok=statement_matches(x.reference,x.gateway,"B2C",x.amount_minor,"SUCCESS" if success else "FAILED") and journal_matches("payout:"+x.reference,"PAYOUT" if success else "UNHOLD",[("HELD",provider,-x.amount_minor),("CLEARING",None,x.amount_minor)] if success else [("HELD",provider,-x.amount_minor),("AVAILABLE",provider,x.amount_minor)])
            x.reconciled=ok;x.save(update_fields=["reconciled"])
            if ok:matched+=1
            else:errors.append({"reference":x.reference,"reason":"PAYOUT_STATEMENT_OR_JOURNAL_MISMATCH"})
    for ref in StatementEntry.objects.exclude(reference__in=seen).values_list("reference",flat=True):
        errors.append({"reference":ref,"reason":"ORPHAN_STATEMENT"})
    for j in Journal.objects.annotate(total=Sum("entries__amount_minor")).exclude(total=0):
        errors.append({"reference":j.reference,"reason":"UNBALANCED_JOURNAL"})
    run=ReconciliationRun.objects.create(actor=actor,matched=matched,discrepancies=errors)
    audit("reconciliation_run",str(run.pk),actor)
    return run
