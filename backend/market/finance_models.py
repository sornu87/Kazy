"""Sandbox financial records. Integers are MZN minor units (centavos)."""
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Payment(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    booking=models.ForeignKey("market.Booking",on_delete=models.PROTECT,related_name="payments")
    gateway=models.CharField(max_length=8)
    reference=models.CharField(max_length=80,unique=True)
    amount_minor=models.PositiveBigIntegerField()
    commission_bps=models.PositiveSmallIntegerField()
    fee_minor=models.PositiveBigIntegerField()
    status=models.CharField(max_length=12,default="PENDING")
    reconciled=models.BooleanField(default=False)
    released=models.BooleanField(default=False)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[
            models.UniqueConstraint(fields=["booking"],condition=Q(status__in=["PENDING","SUCCEEDED"]),name="one_active_finance_payment"),
            models.CheckConstraint(condition=Q(amount_minor__gt=0,fee_minor__lte=models.F("amount_minor"),commission_bps__lte=10000),name="valid_payment_amount"),
        ]

class GatewayEvent(models.Model):
    event_id=models.CharField(max_length=100,primary_key=True)
    payment=models.ForeignKey(Payment,on_delete=models.PROTECT)
    fingerprint=models.CharField(max_length=64)
    created_at=models.DateTimeField(auto_now_add=True)

class StatementEntry(models.Model):
    gateway=models.CharField(max_length=8)
    reference=models.CharField(max_length=100,unique=True)
    kind=models.CharField(max_length=10)
    amount_minor=models.PositiveBigIntegerField()
    outcome=models.CharField(max_length=10)
    created_at=models.DateTimeField(auto_now_add=True)

class Journal(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    reference=models.CharField(max_length=120,unique=True)
    kind=models.CharField(max_length=20)
    created_at=models.DateTimeField(auto_now_add=True)

class LedgerEntry(models.Model):
    journal=models.ForeignKey(Journal,on_delete=models.PROTECT,related_name="entries")
    account=models.CharField(max_length=20)
    provider=models.ForeignKey("market.Provider",null=True,on_delete=models.PROTECT,related_name="ledger_entries")
    amount_minor=models.BigIntegerField()
    class Meta:
        constraints=[models.CheckConstraint(condition=~Q(amount_minor=0),name="ledger_nonzero_entry")]
        indexes=[models.Index(fields=["provider","account"])]

class Payout(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    provider=models.ForeignKey("market.Provider",on_delete=models.PROTECT)
    gateway=models.CharField(max_length=8)
    amount_minor=models.PositiveBigIntegerField()
    reference=models.CharField(max_length=100,unique=True)
    idempotency_key=models.CharField(max_length=100)
    status=models.CharField(max_length=12,default="REQUESTED")
    reconciled=models.BooleanField(default=False)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        permissions=[("manage_finance","Can manage sandbox payments and payouts")]
        constraints=[models.UniqueConstraint(fields=["provider","idempotency_key"],name="unique_payout_request"),models.CheckConstraint(condition=Q(amount_minor__gt=0),name="positive_payout")]

class PayoutApproval(models.Model):
    payout=models.ForeignKey(Payout,on_delete=models.PROTECT,related_name="approvals")
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["payout","actor"],name="distinct_payout_approval")]

class ReconciliationRun(models.Model):
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.PROTECT)
    matched=models.PositiveIntegerField()
    discrepancies=models.JSONField(default=list)
    created_at=models.DateTimeField(auto_now_add=True)

class FinanceAudit(models.Model):
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.PROTECT)
    action=models.CharField(max_length=40)
    reference=models.CharField(max_length=120)
    created_at=models.DateTimeField(auto_now_add=True)
