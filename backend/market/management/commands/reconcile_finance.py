from django.core.management.base import BaseCommand
from market.finance import reconcile
class Command(BaseCommand):
    help="Local sandbox reconciliation; no external service access."
    def handle(self,*args,**kwargs):
        run=reconcile()
        self.stdout.write(f"Reconciliation {run.pk}: {run.matched} matched; {len(run.discrepancies)} discrepancies.")
