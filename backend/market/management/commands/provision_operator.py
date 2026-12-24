import getpass
import re
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from market.models import Profile
from market.security import audit

PERMISSIONS={"operations":"manage_portal","verification":"review_verification","finance":"manage_finance"}

class Command(BaseCommand):
    help="Create a new operations user with explicit permissions; password entered privately, OTP at login."
    def add_arguments(self, parser):
        parser.add_argument("phone")
        parser.add_argument("--name",required=True)
        parser.add_argument("--permission",action="append",choices=PERMISSIONS,required=True)
    @transaction.atomic
    def handle(self,*args,**opts):
        phone=opts["phone"];name=opts["name"].strip()
        if not re.fullmatch(r"\+258[0-9]{9}",phone) or not 1<=len(name)<=100:raise CommandError("Use +258 seguido de nove dígitos e um nome válido.")
        if get_user_model().objects.filter(username=phone).exists():raise CommandError("Conta existe; não é permitida promoção automática.")
        pwd=getpass.getpass("Palavra-passe do operador: ")
        if pwd!=getpass.getpass("Confirme a palavra-passe: "):raise CommandError("Palavras-passe diferentes.")
        user=get_user_model()(username=phone,first_name=name)
        try:password_validation.validate_password(pwd,user)
        except ValidationError as e:raise CommandError(" ".join(e.messages))
        user.set_password(pwd);user.save()
        Profile.objects.create(user=user,role="operations")
        for role in set(opts["permission"]):
            user.user_permissions.add(Permission.objects.get(content_type__app_label="market",codename=PERMISSIONS[role]))
        audit("portal_operator_provisioned",user)
        self.stdout.write("Operador criado. A verificação do telefone por OTP é obrigatória.")
