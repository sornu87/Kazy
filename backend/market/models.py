import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=10, choices=[("client","Client"),("provider","Provider")])
    consent_version = models.CharField(max_length=20, default="dev-v1")
    phone_verified = models.BooleanField(default=False)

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
    method = models.CharField(max_length=10, choices=[("mock","Mock"),("cash","Cash")])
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
