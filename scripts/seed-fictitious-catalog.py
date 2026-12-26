"""Fictitious catalog for the isolated local sandbox only."""
import os
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from market.models import Category, Service, Provider, Profile, Verification

if os.environ.get("KAZY_FICTITIOUS_SEED_TARGET") != "kazy-dynamic-test-20261226":
    raise RuntimeError("Explicit sandbox target required")
if not (settings.DEBUG and settings.KAZY_DEV_OTP and settings.KAZY_SMS_BACKEND == "development" and settings.KAZY_FINANCE_SANDBOX):
    raise RuntimeError("Development OTP and finance sandbox required")
if connection.settings_dict["HOST"] != "db" or connection.settings_dict["NAME"] != "kazy_dev":
    raise RuntimeError("Unexpected database")

rows = [
    ("sandbox-script-01", "sandbox-script-01", "Profissional Teste 01", "clean", "Servico de limpeza ficticio", 25000),
    ("sandbox-script-02", "sandbox-script-02", "Profissional Teste 02", "garden", "Servico de jardim ficticio", 30000),
]
User = get_user_model()
dry_run = os.environ.get("KAZY_FICTITIOUS_DRY_RUN") == "1"
with transaction.atomic():
    for key, username, name, category_id, service_name, rate in rows:
        if User.objects.filter(username=username).exists() or Provider.objects.filter(pk=key).exists() or Service.objects.filter(pk=key).exists():
            raise RuntimeError("Identifier already exists: " + key)
    for key, username, name, category_id, service_name, rate in rows:
        category = Category.objects.get(pk=category_id, active=True)
        user = User.objects.create_user(username=username, first_name=name, password=None)
        Profile.objects.create(user=user, role="provider", phone_verified=True)
        provider = Provider.objects.create(id=key, user=user, name=name, description="Perfil ficticio para testes locais", image="", thumb="", zone="Sandbox", approved=True, available=True)
        provider.categories.add(category)
        Verification.objects.create(provider=provider, status="APPROVED", reason="Fictitious local sandbox")
        Service.objects.create(id=key, category=category, name=service_name, rate_minor=rate, primary=False)
    if dry_run:
        transaction.set_rollback(True)
print("Dry run rolled back" if dry_run else "Created 2 fictitious providers and 2 services")
