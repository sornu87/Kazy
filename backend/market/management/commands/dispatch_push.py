import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from market.push import dispatch
class Command(BaseCommand):
    help="Drain local/authorized Expo push outbox; optional single worker."
    def add_arguments(self,parser):parser.add_argument("--loop",action="store_true")
    def handle(self,*args,**options):
        while True:
            close_old_connections()
            n=dispatch()
            if not options["loop"]:
                self.stdout.write(f"Processed {n} outbox rows.");return
            time.sleep(5 if not n else 1)
