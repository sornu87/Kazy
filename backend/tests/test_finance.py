from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.db.models import Sum
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from market.models import Booking, Profile, Payment, Journal, StatementEntry, Payout
from market.gateways import callback, signature

@override_settings(DEBUG=True,KAZY_FINANCE_SANDBOX=True,KAZY_COMMISSION_BPS=1000)
class FinanceTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        with patch.dict("os.environ",{"KAZY_DEMO_PASSWORD":"test-password-123"}):
            call_command("seed_demo")
        U=get_user_model()
        cls.customer=U.objects.get(username="+258840000001")
        cls.professional=U.objects.get(username="+258840000002")
        cls.other=U.objects.get(username="+258840000003")
        cls.ops=[]
        for n in range(3):
            u=U.objects.create_user(username=f"+25884000009{n}")
            Profile.objects.create(user=u,role="operations",phone_verified=True)
            if n<2:u.user_permissions.add(Permission.objects.get(codename="manage_finance"))
            cls.ops.append(u)
    def as_user(self,user):self.client.force_authenticate(user)
    def post(self,path,data=None,expected=200,key=None):
        r=self.client.post("/api/v1"+path,data or {},format="json",**({"HTTP_IDEMPOTENCY_KEY":key} if key else {}))
        self.assertEqual(r.status_code,expected,getattr(r,"data",None))
        return r.data
    def get(self,path,expected=200):
        r=self.client.get("/api/v1"+path);self.assertEqual(r.status_code,expected,r.data);return r.data
    def booking(self,gateway="mpesa",expected=201):
        self.as_user(self.customer)
        a=self.post("/addresses",{"label":"Casa","text":"Fictícia"},201)
        q=self.post("/quotes",{"provider":"amelia","service":"clean","hours":2},201)
        return self.post("/bookings",{"address_id":a["id"],"quote_id":q["id"],"date":(timezone.localdate()+timedelta(days=2)).isoformat(),"time":"10:00","method":gateway},expected,key=str(q["id"]))
    def simulate(self,p,outcome="SUCCESS",expected=200):
        return self.post(f"/payments/{p['id']}/simulate",{"outcome":outcome},expected)
    def complete(self,b):
        self.as_user(self.professional)
        for op in ("accept","start","complete"):self.post(f"/bookings/{b['id']}/{op}")
    def payout(self,amount=50000,key="payout-1",expected=201):
        self.as_user(self.professional)
        return self.post("/me/payouts",{"amount_minor":amount,"gateway":"emola"},expected,key)
    def action(self,x,op,actor,expected=200,outcome=None):
        self.as_user(actor)
        return self.post(f"/finance/payouts/{x['id']}/{op}",{"outcome":outcome} if outcome else {},expected)
    def test_end_to_end_balanced_commission_and_dual_approval(self):
        b=self.booking();p=b["payment"]
        self.assertEqual(p["status"],"PENDING");self.assertEqual(p["fee_minor"],9000)
        self.as_user(self.professional);self.post(f"/bookings/{b['id']}/accept",expected=409)
        self.as_user(self.other);self.simulate(p,expected=403)
        self.as_user(self.customer);self.simulate(p);self.simulate(p)
        self.assertEqual(Journal.objects.count(),1)
        self.as_user(self.professional);self.assertEqual(self.get("/me/wallet")["available_minor"],0)
        self.complete(b);self.assertEqual(self.get("/me/wallet")["available_minor"],81000)
        x=self.payout();self.assertEqual(self.payout()["id"],x["id"])
        self.payout(50001,expected=409);self.payout(50000,"overdraw",409)
        self.assertEqual(self.get("/me/wallet")["held_minor"],50000)
        self.action(x,"approve",self.ops[2],403)
        self.action(x,"approve",self.ops[0]);self.action(x,"approve",self.ops[0])
        self.action(x,"dispatch",self.ops[0],409,"SUCCESS")
        self.assertEqual(self.action(x,"approve",self.ops[1])["status"],"APPROVED")
        self.assertEqual(self.action(x,"dispatch",self.ops[0],outcome="SUCCESS")["status"],"PAID")
        self.action(x,"dispatch",self.ops[0],outcome="SUCCESS")
        self.assertEqual(self.post("/finance/reconciliation",expected=201)["discrepancies"],[])
        self.as_user(self.professional);w=self.get("/me/wallet")
        self.assertEqual((w["available_minor"],w["held_minor"]),(31000,0))
        for j in Journal.objects.all():self.assertEqual(j.entries.aggregate(n=Sum("amount_minor"))["n"],0)
    def test_failed_emola_retry_cancel_refund(self):
        b=self.booking("emola");p=b["payment"]
        self.assertEqual(self.simulate(p,"FAILED")["status"],"FAILED")
        next_p=self.post(f"/bookings/{b['id']}/payments",expected=201)
        self.assertNotEqual(p["id"],next_p["id"])
        self.simulate(next_p);self.post(f"/bookings/{b['id']}/cancel")
        self.assertEqual(Payment.objects.get(pk=next_p["id"]).status,"REFUNDED")
        self.as_user(self.professional);self.assertEqual(self.get("/me/wallet")["available_minor"],0)
        self.as_user(self.ops[0]);self.assertEqual(self.post("/finance/reconciliation",expected=201)["discrepancies"],[])
    def test_payout_failure_and_rejection_restore_balance(self):
        b=self.booking();self.simulate(b["payment"]);self.complete(b)
        x=self.payout();self.action(x,"approve",self.ops[0]);self.action(x,"approve",self.ops[1])
        self.assertEqual(self.action(x,"dispatch",self.ops[1],outcome="FAILED")["status"],"FAILED")
        self.as_user(self.professional);self.assertEqual(self.get("/me/wallet")["available_minor"],81000)
        y=self.payout(50000,"second");self.action(y,"reject",self.ops[0])
        self.as_user(self.professional);self.assertEqual(self.get("/me/wallet")["available_minor"],81000)
    def test_webhook_integrity_and_reconciliation(self):
        b=self.booking();p=Payment.objects.get(pk=b["payment"]["id"]);body=callback(p,"SUCCESS")
        from rest_framework.test import APIClient
        self.client=APIClient()
        url="/api/v1/sandbox/webhooks/mpesa"
        self.assertEqual(self.client.post(url,body,format="json",HTTP_X_KAZY_SANDBOX_SIGNATURE="bad").status_code,403)
        wrong={**body,"amount_minor":1}
        self.assertEqual(self.client.post(url,wrong,format="json",HTTP_X_KAZY_SANDBOX_SIGNATURE=signature("mpesa",wrong)).status_code,409)
        self.assertEqual(self.client.post(url,body,format="json",HTTP_X_KAZY_SANDBOX_SIGNATURE=signature("mpesa",body)).status_code,200)
        self.as_user(self.professional);self.post(f"/bookings/{b['id']}/accept",expected=409)
        self.as_user(self.ops[0]);self.assertEqual(len(self.post("/finance/reconciliation",expected=201)["discrepancies"]),1)
        StatementEntry.objects.create(reference=p.reference,gateway="mpesa",kind="C2B",amount_minor=p.amount_minor,outcome="SUCCESS")
        self.assertEqual(self.post("/finance/reconciliation",expected=201)["discrepancies"],[])
        self.complete(b)
    @override_settings(KAZY_FINANCE_SANDBOX=False)
    def test_disabled(self):
        self.booking(expected=403);self.assertFalse(Booking.objects.exists())
        self.as_user(self.professional);self.get("/me/wallet",403)
