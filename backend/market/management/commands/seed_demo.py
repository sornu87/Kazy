import os
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from market.models import Category, Service, Provider, Profile, Verification

class Command(BaseCommand):
    help="Seed fictional local development data. Set KAZY_DEMO_PASSWORD (>=8 characters)."
    @transaction.atomic
    def handle(self,*args,**kwargs):
        password=os.environ.get("KAZY_DEMO_PASSWORD","")
        if not (settings.DEBUG or settings.KAZY_STAGING) or len(password)<8: raise CommandError("Development only; set KAZY_DEMO_PASSWORD (>=8 characters).")
        rows=[("clean","Limpeza","catClean","Limpeza doméstica",450),("laundry","Lavandaria","catLaundry","Lavagem e engomadoria",300),("garden","Jardinagem","catGarden","Manutenção de jardim",400),("plumb","Canalização","catPlumb","Reparação de canalização",650),("electric","Electricidade","catElectric","Reparação eléctrica",650),("paint","Pintura","catPaint","Pintura doméstica",500)]
        for key,name,image,svc,rate in rows:
            c,_=Category.objects.update_or_create(id=key,defaults={"name":name,"image":image})
            Service.objects.update_or_create(id=key,defaults={"category":c,"name":svc,"rate_minor":rate*100})
        for key,name,rate in [("sofa","Limpeza de Sofás",400),("kitchen","Limpeza de Cozinha",300)]:
            Service.objects.update_or_create(id=key,defaults={"category_id":"clean","name":name,"rate_minor":rate*100,"primary":False})
        def account(number,name,role):
            user,created=get_user_model().objects.get_or_create(username=number,defaults={"first_name":name})
            if not created and getattr(getattr(user,"profile",None),"role",None)!=role: raise CommandError("Existing account mismatch.")
            if created: user.set_password(password);user.save()
            Profile.objects.update_or_create(user=user,defaults={"role":role,"phone_verified":True})
            return user
        account("+258840000001","Nurdine Demo","client")
        for i,(key,name,image,skills) in enumerate([("amelia","Amélia M.","proAmelia",["clean","laundry"]),("mateus","Mateus C.","proMateus",["clean","garden","plumb"]),("albertina","Albertina M.","proAlbertina",["clean","electric","paint"])],2):
            user=account("+25884000000"+str(i),name,"provider")
            p,_=Provider.objects.update_or_create(id=key,defaults={"user":user,"name":name,"description":"Perfil fictício de demonstração","image":image,"thumb":image,"approved":True,"available":True,"experience":5,"rating":"4.9","reviews":12})
            p.categories.set(skills)
            Verification.objects.update_or_create(provider=p,defaults={"status":"APPROVED","reason":"Fictional seed only"})
        self.stdout.write("Fictional catalog and four development accounts seeded.")
