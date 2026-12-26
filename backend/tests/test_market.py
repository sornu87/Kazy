from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from market.models import Booking, BookingEvent, Profile
from unittest.mock import patch

@override_settings(DEBUG=True,KAZY_SIGNUP_ENABLED=True,KAZY_DEV_OTP=True,KAZY_SMS_BACKEND="development",KAZY_OTP_COOLDOWN=0)
class MarketTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        with patch.dict("os.environ",{"KAZY_DEMO_PASSWORD":"test-password-123"}), override_settings(DEBUG=True):
            call_command("seed_demo")
        u=get_user_model().objects.create_user(username="+258840000010",password="test-password-123",first_name="Other")
        Profile.objects.create(user=u,role="client")
    def setUp(self):cache.clear()
    def login(self,number="+258840000001"):
        self.client.credentials()
        ch=self.client.post("/api/v1/auth/otp/request",{"phone":number,"password":"test-password-123","purpose":"login"},format="json")
        self.assertEqual(ch.status_code,202,ch.data)
        r=self.client.post("/api/v1/auth/otp/verify",{"challenge_id":ch.data["challenge_id"],"code":ch.data["development_code"]},format="json")
        self.assertEqual(r.status_code,200,r.data)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["access"])
        return r.data
    def create_inputs(self,provider="amelia",service="clean",hours=2):
        r=self.client.post("/api/v1/addresses",{"label":"Casa","text":"Morada fictícia"},format="json")
        self.assertEqual(r.status_code,201,r.data)
        a=r.data["id"]
        q=self.client.post("/api/v1/quotes",{"provider":provider,"service":service,"hours":hours,"rate_minor":1},format="json")
        self.assertEqual(q.status_code,201,q.data)
        self.assertEqual(q.data["totalMinor"],90000)
        return {"address_id":a,"quote_id":q.data["id"],"date":(timezone.localdate()+timedelta(days=2)).isoformat(),"time":"10:00","notes":"demo","method":"mock"}
    def create(self, data, key="test-key"):
        return self.client.post("/api/v1/bookings",data,format="json",HTTP_IDEMPOTENCY_KEY=key)
    def test_anonymous_denied(self):
        self.assertEqual(self.client.get("/api/v1/bookings").status_code,401)
    def test_registration_no_escalation(self):
        ch=self.client.post("/api/v1/auth/otp/request",{"phone":"840000099","purpose":"register"},format="json")
        body={"challenge_id":ch.data["challenge_id"],"code":ch.data["development_code"],"name":"Demo","password":"demo-password","consent":True,"role":"operations"}
        self.assertEqual(self.client.post("/api/v1/auth/otp/verify",body,format="json").status_code,400)
        body["role"]="provider"
        r=self.client.post("/api/v1/auth/otp/verify",body,format="json")
        self.assertEqual(r.status_code,201,r.data);self.assertEqual(r.data["user"]["role"],"provider");self.assertTrue(r.data["user"]["verified"]);self.assertEqual(r.data["user"]["verification_status"],"PENDING")
    def test_catalog_and_filter(self):
        self.login();self.assertEqual(len(self.client.get("/api/v1/categories").data),6)
        self.assertEqual([x["id"] for x in self.client.get("/api/v1/providers?category=plumb").data],["mateus"])
    def test_booking_lifecycle_and_privacy(self):
        self.login();d=self.create_inputs();b=self.create(d);self.assertEqual(b.status_code,201,b.data);pk=b.data["id"]
        self.assertEqual(self.create(d).data["id"],pk);self.assertEqual(Booking.objects.count(),1)
        self.assertEqual(self.create({**d,"notes":"changed"}).status_code,409)
        self.assertEqual(self.client.post(f"/api/v1/bookings/{pk}/accept").status_code,403)
        self.login("+258840000010");self.assertEqual(self.client.get(f"/api/v1/bookings/{pk}").status_code,404)
        self.assertEqual(self.create(d,"foreign").status_code,404)
        self.login("+258840000003");self.assertEqual(self.client.get(f"/api/v1/bookings/{pk}").status_code,404)
        self.login("+258840000002");self.assertEqual(self.client.get(f"/api/v1/bookings/{pk}").data["address"],"")
        self.assertEqual(self.client.post(f"/api/v1/bookings/{pk}/start").status_code,409)
        self.assertEqual(self.client.post(f"/api/v1/bookings/{pk}/messages",{"body":"hello"}).status_code,403)
        self.assertEqual(self.client.post(f"/api/v1/bookings/{pk}/accept").status_code,200)
        self.assertEqual(self.client.get(f"/api/v1/bookings/{pk}").data["address"],"Morada fictícia")
        self.assertEqual(self.client.post(f"/api/v1/bookings/{pk}/messages",{"body":"Tudo bem?"}).status_code,201)
        self.assertEqual(self.client.post(f"/api/v1/bookings/{pk}/start").status_code,200)
        self.assertEqual(self.client.post(f"/api/v1/bookings/{pk}/complete").status_code,200)
        self.login();self.assertEqual(self.client.get("/api/v1/bookings").data[0]["status"],"COMPLETED")
        self.assertEqual(self.client.get(f"/api/v1/bookings/{pk}/messages").data[0]["body"],"Tudo bem?")
        self.assertEqual(BookingEvent.objects.count(),4)
    def test_overlap(self):
        self.login();self.assertEqual(self.create(self.create_inputs()).status_code,201)
        self.assertEqual(self.create(self.create_inputs(),"second").status_code,409)
    def test_logout_revokes_token(self):
        self.login();self.assertEqual(self.client.post("/api/v1/auth/logout").status_code,204)
        self.assertEqual(self.client.get("/api/v1/me").status_code,401)
    def test_unavailable_provider(self):
        self.login("+258840000002");self.assertEqual(self.client.patch("/api/v1/me/availability",{"available":False},format="json").status_code,200)
        self.login();self.assertEqual(self.client.post("/api/v1/quotes",{"provider":"amelia","service":"clean","hours":2},format="json").status_code,404)
    def test_expired_quote(self):
        from market.models import Quote
        self.login();d=self.create_inputs();Quote.objects.filter(pk=d["quote_id"]).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.create(d).status_code,409)
    def test_my_provider_profile_is_scoped(self):
        from market.models import Provider
        self.assertEqual(self.client.get("/api/v1/me/provider").status_code,401)
        self.login()
        self.assertEqual(self.client.get("/api/v1/me/provider").status_code,403)
        self.login("+258840000002")
        provider=Provider.objects.get(user__username="+258840000002")
        provider.description="Persisted profile"
        provider.save(update_fields=["description"])
        r=self.client.get("/api/v1/me/provider")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.data["description"],"Persisted profile")
        self.assertEqual(r.data["categories"],[{"id":c.pk,"name":c.name} for c in provider.categories.order_by("id")])
        provider.categories.clear()
        self.assertEqual(self.client.get("/api/v1/me/provider").data["categories"],[])