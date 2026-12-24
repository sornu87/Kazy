"""Participant-scoped reviews, complaints, inbox and device registration."""
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import transaction
from django.db.models import Avg,Count,Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied,ValidationError
from rest_framework.response import Response
from .models import Booking,Provider,Review,Complaint,ComplaintEvent,Notification,PushDevice,PortalEvent
from .notifications import notify
from .finance import Conflict
from .portal import require,page,search,status_filter

KINDS=("QUALITY","NO_SHOW","PAYMENT","CONDUCT","OTHER")
STATES=("OPEN","IN_REVIEW","RESOLVED")
class ReviewInput(serializers.Serializer):
    rating=serializers.IntegerField(min_value=1,max_value=5)
    comment=serializers.CharField(max_length=500,allow_blank=True,required=False,default="")
class ComplaintInput(serializers.Serializer):
    category=serializers.ChoiceField(choices=KINDS)
    description=serializers.CharField(min_length=5,max_length=1000)
class DeviceInput(serializers.Serializer):
    token=serializers.RegexField(r"^(?:ExpoPushToken|ExponentPushToken)\[[A-Za-z0-9_-]{8,120}\]$",max_length=150)
    platform=serializers.ChoiceField(choices=["android","ios"])
def data(cls,request):
    s=cls(data=request.data);s.is_valid(raise_exception=True);return s.validated_data
def participant(request,pk):
    return get_object_or_404(Booking.objects.filter(Q(client=request.user)|Q(provider__user=request.user)),pk=pk)
def review_data(r):
    return {"rating":r.rating,"comment":r.comment,"created_at":r.created_at}
def complaint_data(c):
    return {"id":str(c.pk),"booking_id":str(c.booking_id),"category":c.category,"description":c.description,"status":c.status,
        "resolution":c.resolution,"created_at":c.created_at,"updated_at":c.updated_at}

@api_view(["GET","POST"])
def review(request,pk):
    b=participant(request,pk)
    if request.method=="GET":
        r=Review.objects.filter(booking=b).first();return Response(review_data(r) if r else {"reviewed":False})
    if b.client_id!=request.user.pk:raise PermissionDenied("Apenas o cliente pode avaliar.")
    d=data(ReviewInput,request)
    with transaction.atomic():
        p=Provider.objects.select_for_update().get(pk=b.provider_id)
        b=Booking.objects.select_for_update().get(pk=pk)
        if b.status!="COMPLETED":raise Conflict("Avalie apenas serviços concluídos.")
        r=Review.objects.filter(booking=b).first()
        if r:
            if (r.rating,r.comment)!=(d["rating"],d["comment"]):raise Conflict("Reserva já avaliada.")
            return Response(review_data(r))
        r=Review.objects.create(booking=b,**d)
        stats=Review.objects.filter(booking__provider=p).aggregate(avg=Avg("rating"),n=Count("pk"))
        p.rating=Decimal(str(stats["avg"])).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP);p.reviews=stats["n"];p.save(update_fields=["rating","reviews"])
        notify(p.user_id,"review_received",b.pk)
    return Response(review_data(r),status=201)

@api_view(["GET"])
def provider_reviews(request,pk):
    get_object_or_404(Provider,pk=pk,approved=True,user__is_active=True)
    # Only rating and date are public to signed-in users. Comments remain private to the booking parties.
    return Response(list(Review.objects.filter(booking__provider_id=pk).order_by("-created_at").values("rating","created_at")[:50]))

@api_view(["GET","POST"])
def complaints(request,pk):
    b=participant(request,pk)
    if request.method=="GET":
        return Response([complaint_data(c) for c in Complaint.objects.filter(booking=b,author=request.user)])
    d=data(ComplaintInput,request)
    with transaction.atomic():
        b=Booking.objects.select_for_update().get(pk=b.pk)
        c=Complaint.objects.filter(booking=b,author=request.user).first()
        if c:
            if (c.category,c.description)!=(d["category"],d["description"]):raise Conflict("Já existe reclamação para esta reserva.")
            return Response(complaint_data(c))
        c=Complaint.objects.create(booking=b,author=request.user,**d)
        ComplaintEvent.objects.create(complaint=c,actor=request.user,status="OPEN")
        notify(request.user.pk,"complaint_updated",c.pk)
    return Response(complaint_data(c),status=201)

@api_view(["GET"])
def my_complaints(request):
    return Response(page(request,Complaint.objects.filter(author=request.user).order_by("-created_at","pk"),complaint_data))

@api_view(["GET"])
def portal_complaints(request):
    require(request,"operations")
    qs=Complaint.objects.select_related("author","booking__provider","booking__quote__service")
    qs=status_filter(request,search(request,qs,"booking_id","author__first_name","booking__provider__name"),STATES)
    return Response(page(request,qs.order_by("-created_at","pk"),lambda c:{**complaint_data(c),"author":c.author.first_name,"service":c.booking.quote.service.name,"provider":c.booking.provider.name}))

@api_view(["GET","POST"])
def portal_complaint(request,pk):
    require(request,"operations")
    if request.method=="GET":
        c=get_object_or_404(Complaint,pk=pk)
        return Response({**complaint_data(c),"events":list(c.events.order_by("created_at").values("status","note","created_at"))})
    new=request.data.get("status");note=request.data.get("note","")
    if new not in ("IN_REVIEW","RESOLVED") or not isinstance(note,str) or not 3<=len(note.strip())<=1000:raise ValidationError("Estado e nota obrigatórios.")
    with transaction.atomic():
        c=get_object_or_404(Complaint.objects.select_for_update(),pk=pk)
        if (c.status,new) not in (("OPEN","IN_REVIEW"),("IN_REVIEW","RESOLVED")):raise Conflict("Transição inválida.")
        c.status=new;c.resolution=note.strip() if new=="RESOLVED" else "";c.save()
        ComplaintEvent.objects.create(complaint=c,actor=request.user,status=new,note=note.strip())
        PortalEvent.objects.create(actor=request.user,action="complaint_"+new.lower(),target=str(c.pk),reason=note.strip()[:240])
        notify(c.author_id,"complaint_updated",c.pk)
    return Response(complaint_data(c))

@api_view(["GET"])
def inbox(request):
    qs=Notification.objects.filter(user=request.user)
    return Response({"unread":qs.filter(read_at__isnull=True).count(),**page(request,qs.order_by("-created_at","pk"),lambda n:{"id":str(n.pk),"kind":n.kind,"title":n.title,"body":n.body,"reference":n.reference,"read_at":n.read_at,"created_at":n.created_at})})

@api_view(["POST"])
def read_notification(request,pk):
    n=get_object_or_404(Notification,user=request.user,pk=pk)
    if not n.read_at:n.read_at=timezone.now();n.save(update_fields=["read_at"])
    return Response({"id":str(n.pk),"read_at":n.read_at})

@api_view(["POST"])
def read_all(request):
    Notification.objects.filter(user=request.user,read_at__isnull=True).update(read_at=timezone.now())
    return Response(status=204)

@api_view(["POST","DELETE"])
def devices(request):
    if not request.auth or not getattr(request.auth,"pk",None):raise PermissionDenied("Sessão obrigatória.")
    if request.method=="DELETE":
        PushDevice.objects.filter(session=request.auth).update(active=False)
        return Response(status=204)
    if settings.KAZY_PUSH_MODE=="disabled":raise PermissionDenied("Push desactivado.")
    d=data(DeviceInput,request)
    with transaction.atomic():
        # Token may be registered again only by its owner, or after old session revocation/expiry.
        from .models import AuthSession
        AuthSession.objects.select_for_update().get(pk=request.auth.pk)
        device,_=PushDevice.objects.get_or_create(token=d["token"],defaults={"session":request.auth,"platform":d["platform"]})
        device=PushDevice.objects.select_for_update().select_related("session").get(pk=device.pk)
        old=device.session
        if old.user_id!=request.user.pk and device.active and not old.revoked_at and old.expires_at>timezone.now():
            raise Conflict("Termine a sessão anterior neste dispositivo.")
        if PushDevice.objects.filter(session=request.auth,active=True).exclude(pk=device.pk).count()>=10:raise Conflict("Limite de dispositivos atingido.")
        if device.session_id!=request.auth.pk:
            from .models import PushDelivery
            PushDelivery.objects.filter(device=device,status__in=["PENDING","SENDING","TICKET"]).update(status="SKIPPED",error="SESSION_CHANGED")
        device.session=request.auth;device.platform=d["platform"];device.active=True;device.save()
    return Response({"registered":True})
