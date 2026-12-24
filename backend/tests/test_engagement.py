from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase,APIClient
from market.models import Profile,Provider,Notification,PushDevice,PushDelivery,ComplaintEvent,Review
from market.security import new_session
from market.push import dispatch

@override_settings(DEBUG=True,KAZY_FINANCE_SANDBOX=True,KAZY_PUSH_MODE="sandbox")
class EngagementTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        with patch.dict("os.environ",{"KAZY_DEMO_PASSWORD":"test-password-123"}):call_command("seed_demo")
        U=get_user_model()
        cls.customer=U.objects.get(username="+258840000001");cls.provider=U.objects.get(username="+258840000002");cls.other=U.objects.get(username="+258840000003")
        cls.ops=U.objects.create_user(username="+258840000091");Profile.objects.create(user=cls.ops,role="operations",phone_verified=True)
        cls.ops.user_permissions.add(Permission.objects.get(codename="manage_portal"))
    def who(self,u):
        self.client=APIClient();self.client.credentials(HTTP_AUTHORIZATION="Bearer "+new_session(u)["access"])
    def post(self,path,body=None,expected=200,key=None):
        r=self.client.post("/api/v1"+path,body or {},format="json",**({"HTTP_IDEMPOTENCY_KEY":key} if key else {}))
        self.assertEqual(r.status_code,expected,getattr(r,"data",None));return r.data
    def get(self,path,expected=200):
        r=self.client.get("/api/v1"+path);self.assertEqual(r.status_code,expected,getattr(r,"data",None));return r.data
    def booking(self):
        self.who(self.customer)
        a=self.post("/addresses",{"label":"Casa","text":"Fictícia"},201)
        q=self.post("/quotes",{"provider":"amelia","service":"clean","hours":2},201)
        return self.post("/bookings",{"address_id":a["id"],"quote_id":q["id"],"date":(timezone.localdate()+timedelta(days=2)).isoformat(),"time":"10:00","method":"mock"},201,str(q["id"]))
    def test_review_only_client_completed_idempotent_and_rating(self):
        b=self.booking();path="/bookings/"+b["id"]+"/review"
        self.assertEqual(self.get(path),{"reviewed":False})
        self.post(path,{"rating":5},409)
        self.who(self.other);self.get(path,404)
        self.who(self.provider);self.post(path,{"rating":5},403)
        for a in ("accept","start","complete"):self.post("/bookings/"+b["id"]+"/"+a)
        self.who(self.customer);self.post(path,{"rating":6},400)
        d={"rating":4,"comment":"Muito bom"};self.post(path,d,201);self.post(path,d)
        self.post(path,{"rating":5},409)
        self.assertEqual(Review.objects.count(),1);self.assertEqual(Provider.objects.get(pk="amelia").reviews,1)
        public=self.get("/providers/amelia/reviews");self.assertNotIn("comment",public[0])
        self.assertEqual(Provider.objects.get(pk="amelia").rating,4)
    def test_complaint_lifecycle_privacy_and_audit(self):
        b=self.booking();path="/bookings/"+b["id"]+"/complaints"
        c=self.post(path,{"category":"QUALITY","description":"Pedido de esclarecimento"},201)
        self.who(self.provider);self.assertEqual(self.get(path),[])
        self.who(self.other);self.get(path,404)
        self.get("/portal/complaints",403)
        self.who(self.ops);self.assertEqual(self.get("/portal/complaints?status=OPEN")["count"],1)
        p="/portal/complaints/"+c["id"]
        self.post(p,{"status":"RESOLVED","note":"Resolvido"},409)
        self.post(p,{"status":"IN_REVIEW","note":"Investigado"})
        self.post(p,{"status":"RESOLVED","note":"Franqueado esclarecimento"})
        self.assertEqual(ComplaintEvent.objects.count(),3)
        self.who(self.customer);self.assertEqual(self.get("/me/complaints")["results"][0]["status"],"RESOLVED")
        self.assertTrue(Notification.objects.filter(user=self.customer,kind="complaint_updated").exists())
    def test_push_outbox_inbox_and_logout(self):
        self.who(self.provider);token="ExpoPushToken[fictional-test-token]"
        self.post("/me/push-devices",{"token":token,"platform":"android"})
        # Another account must not take an active registration.
        self.who(self.other);self.post("/me/push-devices",{"token":token,"platform":"android"},409)
        b=self.booking()
        self.assertEqual(PushDelivery.objects.count(),1)
        dispatch();self.assertEqual(PushDelivery.objects.get().status,"SIMULATED")
        self.who(self.provider);n=self.get("/me/notifications")["results"][0];self.assertEqual(n["kind"],"booking_requested")
        self.who(self.customer);self.post("/me/notifications/"+n["id"]+"/read",expected=404)
        self.who(self.provider);self.post("/me/notifications/"+n["id"]+"/read");self.assertEqual(self.get("/me/notifications")["unread"],0)
        self.get("/portal/monitoring",403)
        self.who(self.ops);m=self.get("/portal/monitoring")
        self.assertGreater(m["requests"],0);self.assertTrue(all(str(b["id"]) not in x["route"] for x in m["routes"]))
    def test_receipt_and_expired_device(self):
        self.who(self.provider)
        self.post("/me/push-devices",{"token":"ExponentPushToken[fictional-receipt-token]","platform":"ios"})
        self.booking()
        with override_settings(KAZY_PUSH_MODE="expo",KAZY_EXPO_ACCESS_TOKEN="fake"):
            with patch("market.push.expo",return_value={"status":"ok","id":"fake-ticket"}):dispatch()
            row=PushDelivery.objects.get();self.assertEqual(row.status,"TICKET")
            PushDelivery.objects.update(next_at=timezone.now())
            with patch("market.push.expo",return_value={"fake-ticket":{"status":"error","details":{"error":"DeviceNotRegistered"}}}):dispatch()
        self.assertEqual(PushDelivery.objects.get().status,"FAILED");self.assertFalse(PushDevice.objects.get().active)
    def test_logout_skips_unsent_push(self):
        self.who(self.provider);self.post("/me/push-devices",{"token":"ExpoPushToken[fictional-logout-token]","platform":"android"})
        client=self.client;self.booking()
        self.client=client;self.post("/auth/logout",expected=204)
        dispatch();self.assertEqual(PushDelivery.objects.get().status,"SKIPPED")
