from datetime import timedelta
from unittest.mock import patch,MagicMock
from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from market.models import Profile,OtpChallenge,AuthSession,RefreshCredential,Provider,VerificationDocument,IdentityEvent,Category
from market.security import digest
from market.sms import send_code,SmsUnavailable

@override_settings(DEBUG=True,KAZY_SIGNUP_ENABLED=True,KAZY_DEV_OTP=True,KAZY_SMS_BACKEND="development",KAZY_OTP_COOLDOWN=0,KAZY_DOCUMENT_KEY=Fernet.generate_key().decode())
class IdentityTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        for n,role in [("840000011","client"),("840000012","operations"),("840000013","provider")]:
            u=get_user_model().objects.create_user(username="+258"+n,password="test-identity-123",first_name=role)
            Profile.objects.create(user=u,role=role)
            if role=="operations":u.user_permissions.add(Permission.objects.get(codename="review_verification",content_type__app_label="market"))
            if role=="provider":Provider.objects.create(id="pending",user=u,name="Fictional",description="demo",image="provider",thumb="provider",available=False)
        Category.objects.create(id="clean",name="Limpeza",image="catClean")
    def setUp(self):cache.clear()
    def post(self,path,body):return self.client.post("/api/v1"+path,body,format="json")
    def begin(self,phone="840000011",purpose="login",password="test-identity-123"):
        self.client.credentials()
        r=self.post("/auth/otp/request",{"phone":phone,"purpose":purpose,"password":password})
        self.assertEqual(r.status_code,202,r.data);return r.data
    def check(self,ch,**extra):return self.post("/auth/otp/verify",{"challenge_id":ch["challenge_id"],"code":ch["development_code"],**extra})
    def login(self,phone="840000011",password="test-identity-123"):
        r=self.check(self.begin(phone,password=password));self.assertEqual(r.status_code,200,r.data)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["access"]);return r.data
    def test_registration_email(self):
        ch=self.begin("+258840000019","register")
        extra={"name":"Email Test","role":"client","password":"test-identity-123","consent":True}
        bad=self.check(ch,email="invalid",**extra)
        self.assertEqual(bad.status_code,400)
        r=self.check(ch,email="test@example.com",**extra)
        self.assertEqual(r.status_code,201,r.data)
        self.assertEqual(r.data["user"]["email"],"test@example.com")
        self.assertEqual(get_user_model().objects.get(pk=r.data["user"]["id"]).email,"test@example.com")
        login=self.login("+258840000019")
        self.assertEqual(login["user"]["email"],"test@example.com")
    def test_password_alone_and_old_token_denied(self):
        self.begin()
        self.assertEqual(self.client.get("/api/v1/me").status_code,401)
        self.assertEqual(self.post("/auth/login",{}).status_code,404)
        self.client.credentials(HTTP_AUTHORIZATION="Token old")
        self.assertEqual(self.client.get("/api/v1/me").status_code,401)
    def test_otp_expiry_replay_and_hash(self):
        ch=self.begin();self.assertNotEqual(OtpChallenge.objects.get(pk=ch["challenge_id"]).digest,ch["development_code"])
        OtpChallenge.objects.filter(pk=ch["challenge_id"]).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.check(ch).status_code,400)
        fresh=self.begin();self.assertEqual(self.check(fresh).status_code,200);self.assertEqual(self.check(fresh).status_code,400)
    def test_wrong_code_lock(self):
        ch=self.begin();wrong="000000" if ch["development_code"]!="000000" else "111111"
        for _ in range(5):self.assertEqual(self.post("/auth/otp/verify",{"challenge_id":ch["challenge_id"],"code":wrong}).status_code,400)
        self.assertEqual(self.check(ch).status_code,400)
        self.assertEqual(OtpChallenge.objects.get(pk=ch["challenge_id"]).attempts,5)
    @override_settings(KAZY_OTP_COOLDOWN=60)
    def test_cooldown(self):
        self.begin();self.assertEqual(self.post("/auth/otp/request",{"phone":"840000011","purpose":"login","password":"test-identity-123"}).status_code,429)
    def test_hourly_rate_limit(self):
        for _ in range(5):self.begin()
        self.assertEqual(self.post("/auth/otp/request",{"phone":"840000011","purpose":"login","password":"test-identity-123"}).status_code,429)
    def test_refresh_rotation_replay_revokes(self):
        auth=self.login();session=AuthSession.objects.get(access_digest=digest(auth["access"]))
        self.assertTrue(RefreshCredential.objects.filter(digest=digest(auth["refresh"])).exists())
        session.access_expires=timezone.now()-timedelta(seconds=1);session.save()
        self.assertEqual(self.client.get("/api/v1/me").status_code,401)
        r=self.post("/auth/refresh",{"refresh":auth["refresh"]});self.assertEqual(r.status_code,200,r.data)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["access"]);self.assertEqual(self.client.get("/api/v1/me").status_code,200)
        self.assertEqual(self.post("/auth/refresh",{"refresh":auth["refresh"]}).status_code,401)
        self.assertEqual(self.client.get("/api/v1/me").status_code,401)
    def test_recovery_revokes_existing_session(self):
        auth=self.login();ch=self.begin(purpose="recovery");r=self.check(ch,password="new-safe-identity-abc");self.assertEqual(r.status_code,200,r.data)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+auth["access"]);self.assertEqual(self.client.get("/api/v1/me").status_code,401)
        self.login(password="new-safe-identity-abc")
    @override_settings(KAZY_SMS_BACKEND="disabled")
    def test_sms_fail_closed(self):
        r=self.post("/auth/otp/request",{"phone":"840000011","purpose":"login","password":"test-identity-123"});self.assertEqual(r.status_code,503);self.assertNotIn("development_code",r.data)
    @override_settings(KAZY_SMS_BACKEND="twilio")
    def test_twilio_contract_no_real_sms(self):
        with patch.dict("os.environ",{"TWILIO_ACCOUNT_SID":"AC123","TWILIO_API_KEY_SID":"SK123","TWILIO_API_KEY_SECRET":"fake","TWILIO_MESSAGING_SERVICE_SID":"MG123"}),patch("market.sms.urlopen") as call:
            response=MagicMock();response.status=201;response.read.return_value=b'{"sid":"SM123"}';call.return_value.__enter__.return_value=response
            r=self.begin();self.assertNotIn("development_code",r);req=call.call_args.args[0];self.assertEqual(req.full_url,"https://api.twilio.com/2010-04-01/Accounts/AC123/Messages.json");self.assertIn(b"MessagingServiceSid=MG123",req.data)
    def test_document_workflow_access_encryption_review(self):
        self.login("840000013")
        self.assertEqual(self.client.patch("/api/v1/me/availability",{"available":True},format="json").status_code,403)
        self.assertEqual(self.post("/operations/providers/pending/approve",{"categories":["clean"]}).status_code,403)
        self.assertEqual(self.post("/me/verification/submit",{}).status_code,409)
        r=self.client.post("/api/v1/me/documents",{"kind":"BI","file":SimpleUploadedFile("bad.exe",b"not a pdf")},format="multipart");self.assertEqual(r.status_code,400)
        for kind in ["BI","NUIT","ADDRESS"]:
            r=self.client.post("/api/v1/me/documents",{"kind":kind,"file":SimpleUploadedFile("fictional.pdf",b"%PDF-1.4 fictional")},format="multipart");self.assertEqual(r.status_code,201,r.data)
        self.assertNotIn(b"%PDF",bytes(VerificationDocument.objects.first().encrypted))
        self.assertEqual(self.post("/me/verification/submit",{}).data["status"],"SUBMITTED")
        self.login();self.assertEqual(self.client.get("/api/v1/operations/providers/pending/documents/BI").status_code,403)
        self.login("840000012");self.assertEqual(len(self.client.get("/api/v1/operations/verifications").data),1)
        download=self.client.get("/api/v1/operations/providers/pending/documents/BI");self.assertEqual(download.content,b"%PDF-1.4 fictional");self.assertEqual(download["Cache-Control"],"no-store")
        r=self.post("/operations/providers/pending/approve",{"categories":["clean"]});self.assertEqual(r.status_code,200,r.data);self.assertTrue(Provider.objects.get(pk="pending").approved)
        self.assertEqual(self.post("/operations/providers/pending/suspend",{"reason":"Fictional QA"}).data["status"],"SUSPENDED")
        self.assertFalse(Provider.objects.get(pk="pending").approved);self.assertTrue(IdentityEvent.objects.filter(action="verification_document_read").exists())
