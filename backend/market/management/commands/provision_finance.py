import getpass
from django.core.management.base import BaseCommand,CommandError
from django.contrib.auth import get_user_model,password_validation
from django.contrib.auth.models import Permission
from django.db import transaction
from django.core.exceptions import ValidationError
from market.models import Profile
from market.security import audit
import re

class Command(BaseCommand):
    help="Provision a finance operator locally; asks password interactively; OTP required at login."
    def add_arguments(self,parser):
        parser.add_argument("phone")
    @transaction.atomic
    def handle(self,*args,**opts):
        phone=opts["phone"]
        if not re.fullmatch(r"\+258[0-9]{9}",phone):raise CommandError("Use +258 and nine digits.")
        if get_user_model().objects.filter(username=phone).exists():raise CommandError("Account already exists; no role promotion permitted.")
        pwd=getpass.getpass("Finance operator password: ")
        try:password_validation.validate_password(pwd)
        except ValidationError as e:raise CommandError(" ".join(e.messages))
        u=get_user_model().objects.create_user(username=phone,password=pwd,first_name="Finance")
        Profile.objects.create(user=u,role="operations")
        u.user_permissions.add(Permission.objects.get(codename="manage_finance",content_type__app_label="market"))
        audit("finance_operator_provisioned",u)
        self.stdout.write("Finance operator created; phone will verify at OTP login.")
