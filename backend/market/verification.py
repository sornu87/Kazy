"""Provider KYC workflow, private encrypted documents, explicit reviewer permission."""
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view,parser_classes
from rest_framework.parsers import MultiPartParser,FormParser
from rest_framework.exceptions import PermissionDenied,ValidationError
from rest_framework.response import Response
from cryptography.fernet import Fernet,InvalidToken
from .models import Provider,Verification,VerificationDocument,Category,Booking,PortalEvent
from .security import audit

KINDS={"BI","NUIT","ADDRESS"}
MAX_BYTES=2*1024*1024

def cipher():
    try:return Fernet(settings.KAZY_DOCUMENT_KEY.encode())
    except (ValueError,TypeError):return None

def reviewer(request):
    if getattr(request.user.profile,"role",None)!="operations" or not request.user.has_perm("market.review_verification"):raise PermissionDenied("Permissão de revisão obrigatória.")

def own(request):
    if request.user.profile.role!="provider":raise PermissionDenied()
    return get_object_or_404(Provider,user=request.user)

def summary(v):
    return {"provider_id":v.provider_id,"status":v.status,"reason":v.reason,"documents":list(v.documents.order_by("kind").values("kind","created_at")),"updated_at":v.updated_at}

@api_view(["GET"])
def status(request):
    p=own(request);v,_=Verification.objects.get_or_create(provider=p)
    return Response(summary(v))

@api_view(["POST"])
@parser_classes([MultiPartParser,FormParser])
def upload(request):
    p=own(request);kind=request.data.get("kind");file=request.FILES.get("file")
    if kind not in KINDS or not file or not 0<file.size<=MAX_BYTES:raise ValidationError("Documento BI, NUIT ou ADDRESS, até 2 MB.")
    content=file.read(MAX_BYTES+1)
    if len(content)>MAX_BYTES:raise ValidationError("Documento demasiado grande.")
    # Allow-list by content signature, not extension or supplied MIME (not malware scanning).
    media="application/pdf" if content.startswith(b"%PDF-") else "image/png" if content.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg" if content.startswith(b"\xff\xd8\xff") else None
    if not media:raise ValidationError("Apenas PDF, PNG ou JPEG.")
    f=cipher()
    if not f:return Response({"detail":"Armazenamento de documentos indisponível."},status=503)
    with transaction.atomic():
        p=Provider.objects.select_for_update().get(pk=p.pk)
        v,_=Verification.objects.get_or_create(provider=p)
        if v.status not in ["PENDING","REJECTED"]:return Response({"detail":"Estado não permite alterar documentos."},status=409)
        VerificationDocument.objects.update_or_create(verification=v,kind=kind,defaults={"encrypted":f.encrypt(content),"media_type":media})
        audit("verification_document_uploaded",p.user,request.user)
        return Response(summary(v),status=201)

@api_view(["POST"])
def submit(request):
    p=own(request)
    with transaction.atomic():
        p=Provider.objects.select_for_update().get(pk=p.pk)
        v,_=Verification.objects.get_or_create(provider=p)
        if v.status not in ["PENDING","REJECTED"] or set(v.documents.values_list("kind",flat=True))!=KINDS:return Response({"detail":"Envie os três documentos antes da submissão."},status=409)
        v.status="SUBMITTED";v.reason="";v.save()
        audit("verification_submitted",p.user,request.user)
        return Response(summary(v))

@api_view(["GET"])
def queue(request):
    reviewer(request)
    return Response([summary(v) for v in Verification.objects.filter(status="SUBMITTED").order_by("updated_at")[:100]])

@api_view(["GET"])
def document(request,pk,kind):
    reviewer(request)
    d=get_object_or_404(VerificationDocument.objects.select_related("verification__provider__user"),verification__provider_id=pk,kind=kind)
    f=cipher()
    if not f:return Response({"detail":"Armazenamento indisponível."},status=503)
    try: content=f.decrypt(bytes(d.encrypted))
    except InvalidToken:return Response({"detail":"Documento indisponível."},status=503)
    audit("verification_document_read",d.verification.provider.user,request.user)
    # Only attachment, no original filename, no inline rendering.
    res=HttpResponse(content,content_type="application/octet-stream")
    res["Content-Disposition"]="attachment; filename=document."+{"application/pdf":"pdf","image/png":"png","image/jpeg":"jpg"}[d.media_type]
    res["Cache-Control"]="no-store";return res

@api_view(["POST"])
def decide(request,pk,decision):
    reviewer(request)
    if decision not in ["approve","reject","suspend","reinstate"]:raise ValidationError("Decisão inválida.")
    reason=request.data.get("reason","")
    if not isinstance(reason,str) or len(reason)>240 or (decision!="approve" and not reason.strip()):raise ValidationError("Motivo obrigatório (até 240 caracteres).")
    with transaction.atomic():
        p=get_object_or_404(Provider.objects.select_for_update(),pk=pk)
        v,_=Verification.objects.get_or_create(provider=p)
        if decision=="suspend":
            if v.status!="APPROVED":return Response({"detail":"Estado inválido."},status=409)
            if Booking.objects.filter(provider=p,status__in=["REQUESTED","CONFIRMED","IN_PROGRESS"]).exists():return Response({"detail":"Resolva reservas activas antes de suspender."},status=409)
            v.status="SUSPENDED"
        elif decision=="reinstate":
            if v.status!="SUSPENDED" or not p.user.is_active or not p.user.profile.phone_verified:return Response({"detail":"Estado inválido."},status=409)
            v.status="APPROVED"
        elif v.status!="SUBMITTED":return Response({"detail":"Estado inválido."},status=409)
        elif decision=="approve":
            ids=request.data.get("categories")
            if not isinstance(ids,list) or not ids or len(ids)>20 or any(not isinstance(x,str) for x in ids):raise ValidationError("Seleccione categorias activas.")
            categories=Category.objects.filter(id__in=ids,active=True)
            if categories.count()!=len(set(ids)):raise ValidationError("Categoria inválida.")
            p.categories.set(categories);v.status="APPROVED"
        else:v.status="REJECTED"
        p.approved=v.status=="APPROVED";p.available=False;p.save(update_fields=["approved","available"])
        v.reason=reason;v.reviewed_by=request.user;v.save()
        audit("verification_"+decision,p.user,request.user)
        PortalEvent.objects.create(actor=request.user,action="verification_"+decision,target=p.pk,reason=reason or "Verificação aprovada")
        return Response(summary(v))
