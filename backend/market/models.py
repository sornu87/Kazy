import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=10, choices=[("client","Client"),("provider","Provider"),("operations","Operations")])
    consent_version = models.CharField(max_length=20, default="dev-v1")
    phone_verified = models.BooleanField(default=False)
    consent_at = models.DateTimeField(null=True)

class Category(models.Model):
    id = models.SlugField(primary_key=True)
    name = models.CharField(max_length=100)
    image = models.CharField(max_length=80)
    active = models.BooleanField(default=True)

class Service(models.Model):
    id = models.SlugField(primary_key=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="services")
    name = models.CharField(max_length=100)
    rate_minor = models.PositiveIntegerField()
    active = models.BooleanField(default=True)
    primary = models.BooleanField(default=True)

class Provider(models.Model):
    id = models.SlugField(primary_key=True)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="provider")
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=300)
    image = models.CharField(max_length=80)
    thumb = models.CharField(max_length=80)
    zone = models.CharField(max_length=80, default="Maputo")
    approved = models.BooleanField(default=False)
    available = models.BooleanField(default=True)
    experience = models.PositiveSmallIntegerField(default=0)
    categories = models.ManyToManyField(Category)
    rating = models.DecimalField(max_digits=2, decimal_places=1, default=0)
    reviews = models.PositiveIntegerField(default=0)

class Address(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    label = models.CharField(max_length=60)
    text = models.CharField(max_length=240)

class Quote(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    service = models.ForeignKey(Service, on_delete=models.PROTECT)
    provider = models.ForeignKey(Provider, on_delete=models.PROTECT)
    hours = models.PositiveSmallIntegerField()
    rate_minor = models.PositiveIntegerField()
    total_minor = models.PositiveIntegerField()
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

class Booking(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    provider = models.ForeignKey(Provider, on_delete=models.PROTECT)
    quote = models.OneToOneField(Quote, on_delete=models.PROTECT)
    address = models.CharField(max_length=240)
    notes = models.CharField(max_length=200, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(max_length=20, default="REQUESTED")
    method = models.CharField(max_length=10, choices=[("mock","Mock"),("cash","Cash"),("mpesa","M-Pesa"),("emola","e-Mola")])
    idempotency_key = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["client","idempotency_key"], name="unique_booking_key"),
            models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="booking_positive_duration"),
        ]
        indexes = [models.Index(fields=["provider","status","starts_at"])]

class BookingEvent(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    status = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

class Message(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

class OtpGate(models.Model):
    phone_key = models.CharField(max_length=64,primary_key=True)
    last_sent = models.DateTimeField(null=True)
    window_start = models.DateTimeField(null=True)
    count = models.PositiveSmallIntegerField(default=0)

class OtpChallenge(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    phone = models.CharField(max_length=16)
    purpose = models.CharField(max_length=12)
    digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes=[models.Index(fields=["phone","purpose","used_at"])]

class AuthSession(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    access_digest = models.CharField(max_length=64,unique=True)
    access_expires = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

class RefreshCredential(models.Model):
    session = models.ForeignKey(AuthSession,on_delete=models.CASCADE,related_name="refreshes")
    digest = models.CharField(max_length=64,unique=True)
    spent_at = models.DateTimeField(null=True)

class Verification(models.Model):
    provider = models.OneToOneField(Provider,on_delete=models.PROTECT,related_name="verification")
    status = models.CharField(max_length=12,choices=[(x,x) for x in ["PENDING","SUBMITTED","APPROVED","REJECTED","SUSPENDED"]],default="PENDING")
    reason = models.CharField(max_length=240,blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.PROTECT,related_name="verification_reviews")
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        permissions=[("review_verification","Can review provider verification")]

class VerificationDocument(models.Model):
    verification = models.ForeignKey(Verification,on_delete=models.CASCADE,related_name="documents")
    kind = models.CharField(max_length=12,choices=[("BI","BI"),("NUIT","NUIT"),("ADDRESS","Address")])
    media_type = models.CharField(max_length=30)
    encrypted = models.BinaryField()
    created_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["verification","kind"],name="one_document_per_kind")]

class IdentityEvent(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL,related_name="+")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL,related_name="+")
    action = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

# Import financial models so Django discovers them and generates migrations.
from .finance_models import (Payment, GatewayEvent, StatementEntry, Journal, LedgerEntry,
                             Payout, PayoutApproval, ReconciliationRun, FinanceAudit)

class PortalEvent(models.Model):
    """Operator actions with mandatory reason; no API permits editing or deleting."""
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=40)
    target = models.CharField(max_length=80)
    reason = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        permissions = [("manage_portal", "Can manage customers and bookings in Kazy portal")]
        indexes = [models.Index(fields=["target","created_at"])]

class Review(models.Model):
    booking = models.OneToOneField(Booking,on_delete=models.PROTECT,related_name="review")
    rating = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=500,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.CheckConstraint(condition=Q(rating__gte=1,rating__lte=5),name="review_rating_1_5")]

class Complaint(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    booking = models.ForeignKey(Booking,on_delete=models.PROTECT,related_name="complaints")
    author = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    category = models.CharField(max_length=20)
    description = models.CharField(max_length=1000)
    status = models.CharField(max_length=12,default="OPEN")
    resolution = models.CharField(max_length=1000,blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["booking","author"],name="one_complaint_per_party")]
        indexes=[models.Index(fields=["status","created_at"])]

class ComplaintEvent(models.Model):
    complaint = models.ForeignKey(Complaint,on_delete=models.PROTECT,related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    status = models.CharField(max_length=12)
    note = models.CharField(max_length=1000,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Notification(models.Model):
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    kind = models.CharField(max_length=40)
    title = models.CharField(max_length=100)
    body = models.CharField(max_length=240)
    reference = models.CharField(max_length=80,blank=True)
    read_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes=[models.Index(fields=["user","read_at","created_at"])]

class PushDevice(models.Model):
    token = models.CharField(max_length=150,unique=True)
    session = models.ForeignKey(AuthSession,on_delete=models.CASCADE)
    platform = models.CharField(max_length=10)
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

class PushDelivery(models.Model):
    notification = models.ForeignKey(Notification,on_delete=models.CASCADE)
    device = models.ForeignKey(PushDevice,on_delete=models.CASCADE)
    status = models.CharField(max_length=16,default="PENDING")
    attempts = models.PositiveSmallIntegerField(default=0)
    ticket = models.CharField(max_length=100,blank=True)
    error = models.CharField(max_length=40,blank=True)
    next_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["notification","device"],name="unique_push_delivery")]
        indexes=[models.Index(fields=["status","next_at"])]
