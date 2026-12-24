"""Executed by manage.py shell in isolated development CI only."""
import os
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import transaction
from market.models import Profile
assert settings.DEBUG and settings.KAZY_DEV_OTP and settings.KAZY_SMS_BACKEND=="development" and settings.KAZY_FINANCE_SANDBOX
password=os.environ["KAZY_DEMO_PASSWORD"]
with transaction.atomic():
    for phone,name,perms in [
        ("+258840000091","Operador CI",["manage_portal","review_verification","manage_finance"]),
        ("+258840000092","Financeiro CI",["manage_finance"]),
    ]:
        u=get_user_model().objects.create_user(username=phone,first_name=name,password=password)
        Profile.objects.create(user=u,role="operations",phone_verified=True)
        u.user_permissions.add(*Permission.objects.filter(content_type__app_label="market",codename__in=perms))
