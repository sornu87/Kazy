"""Create fictional accounts only for a clean development database."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command
from django.db import transaction
from market.models import Category, Service, Provider, Booking, Profile

class Command(BaseCommand):
    help = "Seed demo data once, only when the local database is empty."

    @transaction.atomic
    def handle(self, *args, **kwargs):
        if not ((settings.DEBUG or settings.KAZY_STAGING) and settings.KAZY_SMS_BACKEND == "development" and settings.KAZY_DEV_OTP):
            raise CommandError("Automatic seed requires the explicit development OTP sandbox.")
        if any(model.objects.exists() for model in (get_user_model(), Category, Service, Provider, Booking, Profile)):
            self.stdout.write("Existing database detected; skipping seed to preserve accounts and approvals.")
            return
        call_command("seed_demo")
