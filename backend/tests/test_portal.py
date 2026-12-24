from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase,APIClient
from market.models import Profile, PortalEvent, Payment, Booking, Provider, AuthSession
from market.security import new_session

@override_settings(DEBUG=True,KAZY_FINANCE_SANDBOX=True,KAZY_COMMISSION_BPS=1000)
class PortalTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        with patch.dict("os.environ",{"KAZY_DEMO_PASSWORD":"test-password-123"}):call_command("seed_demo")
        U=get_user_model()
        cls.customer=U.objects.get(username="+258840000001")
        cls.provider=U.objects.get(username="+258840000002")
        def op(number,*permissions):
            u=U.objects.create_user(username=number,first_name=number)
            Profile.objects.create(user=u,role="operations",phone_verified=True)
            for p in permissions:u.user_permissions.add(Permission.objects.get(codename=p))
            return u
        cls.ops=op("+258840000091","manage_portal")
        cls.review=op("+258840000092","review_verification")
        cls.finance=op("+258840000093","manage_finance")
        cls.finance2=op("+258840000094","manage_finance")
        cls.no_access=op("+258840000095")
        cls.all=op("+258840000096","manage_portal","review_verification","manage_finance")
    def as_user(self,u):self.client.force_authenticate(u)
    def get(self,path,expected=200):
        r=self.client.get("/api/v1"+path);self.assertEqual(r.status_code,expected,getattr(r,"data",None));return r
    def post(self,path,body=None,expected=200,key=None):
        r=self.client.post("/api/v1"+path,body or {},format="json",**({"HTTP_IDEMPOTENCY_KEY":key} if key else {}))
        self.assertEqual(r.status_code,expected,getattr(r,"data",None));return r.data
    def create_booking(self):
        self.as_user(self.customer)
        a=self.post("/addresses",{"label":"Casa","text":"Fictícia"},201)
        q=self.post("/quotes",{"provider":"amelia","service":"clean","hours":2},201)
        b=self.post("/bookings",{"address_id":a["id"],"quote_id":q["id"],"date":(timezone.localdate()+timedelta(days=2)).isoformat(),"time":"10:00","method":"mpesa"},201,str(q["id"]))
        self.post("/payments/"+b["payment"]["id"]+"/simulate",{"outcome":"SUCCESS"})
        return b
    def test_permissions_and_privacy(self):
        self.get("/portal/session",401)
        for u in [self.customer,self.provider,self.no_access]:
            self.as_user(u);self.get("/portal/session",403);self.get("/portal/report",403)
        self.as_user(self.ops)
        self.assertEqual(self.get("/portal/session").data["capabilities"],{"operations":True,"verification":False,"finance":False})
        self.assertNotIn("finance",self.get("/portal/report").data)
        self.get("/portal/payments",403);self.get("/portal/payouts",403)
        self.get("/portal/categories",403)
        self.assertNotIn("encrypted",str(self.get("/portal/providers").data))
        self.as_user(self.review);self.get("/portal/providers");self.get("/portal/categories")
        self.get("/portal/customers",403);self.get("/portal/bookings",403)
        self.as_user(self.finance);self.get("/portal/payments");self.get("/portal/payouts");self.get("/portal/customers",403)
        self.assertNotIn("operations",self.get("/portal/report").data)
    def test_customer_suspend_revoke_and_reactivate(self):
        creds=new_session(self.customer);client=APIClient();client.credentials(HTTP_AUTHORIZATION="Bearer "+creds["access"])
        self.assertEqual(client.get("/api/v1/me").status_code,200)
        self.as_user(self.ops)
        self.assertEqual(self.get("/portal/customers?q=Nurdine&size=1").data["count"],1)
        self.get("/portal/customers?size=101",400)
        path=f"/portal/customers/{self.customer.pk}"
        self.post(path+"/suspend",{},400)
        self.post(path+"/suspend",{"reason":"Teste de suspensão"})
        self.assertTrue(AuthSession.objects.filter(user=self.customer,revoked_at__isnull=False).exists())
        self.assertEqual(client.get("/api/v1/me").status_code,401)
        self.post(path+"/reactivate",{"reason":"Caso resolvido"})
        self.assertEqual(client.get("/api/v1/me").status_code,401)
        self.assertEqual(PortalEvent.objects.count(),2)
        self.assertEqual(self.get("/portal/audit").data["count"],2)
        self.post(f"/portal/customers/{self.ops.pk}/suspend",{"reason":"Teste"},404)
    def test_cancel_refund_and_prevent_suspension_active(self):
        b=self.create_booking();self.as_user(self.ops)
        self.post(f"/portal/customers/{self.customer.pk}/suspend",{"reason":"Teste"},409)
        self.assertEqual(self.get("/portal/bookings?status=REQUESTED").data["count"],1)
        self.assertEqual(self.get("/portal/bookings?q="+b["id"]).data["count"],1)
        self.assertNotIn("payments",self.get("/portal/bookings/"+b["id"]).data)
        self.as_user(self.review);self.post("/operations/providers/amelia/suspend",{"reason":"Teste"},409)
        self.as_user(self.ops)
        self.post("/portal/bookings/"+b["id"]+"/cancel",{"reason":"Pedido do cliente"})
        self.assertEqual(Payment.objects.get(pk=b["payment"]["id"]).status,"REFUNDED")
        self.assertEqual(Booking.objects.get(pk=b["id"]).status,"CANCELLED")
        self.post("/portal/bookings/"+b["id"]+"/cancel",{"reason":"Duplicado"},409)
        self.assertEqual(self.get("/portal/bookings/"+b["id"]).data["admin_events"][0]["reason"],"Pedido do cliente")
        self.as_user(self.review);self.post("/operations/providers/amelia/suspend",{"reason":"Teste"})
        self.post("/operations/providers/amelia/reinstate",{"reason":"Revisto"})
        self.assertTrue(Provider.objects.get(pk="amelia").approved)
        self.assertFalse(Provider.objects.get(pk="amelia").available)
    def test_reports_finance_and_payouts(self):
        b=self.create_booking();self.as_user(self.provider)
        for action in ("accept","start","complete"):self.post("/bookings/"+b["id"]+"/"+action)
        payout=self.post("/me/payouts",{"amount_minor":10000,"gateway":"emola"},201,"portal-test-payout")
        self.as_user(self.finance)
        p=self.get("/portal/payouts").data["results"][0];self.assertFalse(p["approved_by_me"])
        self.post("/finance/payouts/"+payout["id"]+"/approve")
        self.assertTrue(self.get("/portal/payouts").data["results"][0]["approved_by_me"])
        self.post("/finance/payouts/"+payout["id"]+"/dispatch",{"outcome":"SUCCESS"},409)
        self.as_user(self.finance2);self.post("/finance/payouts/"+payout["id"]+"/approve")
        self.post("/finance/payouts/"+payout["id"]+"/dispatch",{"outcome":"SUCCESS"})
        self.as_user(self.all)
        d=self.get("/portal/report").data;self.assertEqual(d["finance"]["commission_minor"],9000)
        self.assertEqual(d["finance"]["paid_out_minor"],10000);self.assertEqual(d["finance"]["available_minor"],71000)
        self.assertEqual(d["operations"]["bookings_by_status"],{"COMPLETED":1})
        self.assertEqual(self.get("/portal/payments").data["count"],1)
        self.assertIn(b"commission_minor,9000",self.get("/portal/report?download=csv").content)
        self.get("/portal/report?from=2020-01-01&to=2026-01-01",400)
    @override_settings(KAZY_FINANCE_SANDBOX=False)
    def test_finance_disabled(self):
        self.as_user(self.finance);self.get("/portal/session",403)
        self.as_user(self.all);self.get("/portal/payments",403)
        self.assertNotIn("finance",self.get("/portal/report").data)
