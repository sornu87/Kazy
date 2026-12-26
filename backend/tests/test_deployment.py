from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.db import DatabaseError
from market.models import Provider, Category

class DeploymentTests(TestCase):
    def test_readiness_success_and_sanitized_failure(self):
        response = self.client.get("/api/v1/ready")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ready", "service": "kazy-api"})
        with patch("kazy.urls.connection.cursor", side_effect=DatabaseError("private details")):
            response = self.client.get("/api/v1/ready")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"status": "unavailable"})

    def test_readiness_html(self):
        response = self.client.get("/api/v1/ready", HTTP_ACCEPT="text/html")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/html"))
        self.assertContains(response, "kazy-api")

    @override_settings(DEBUG=True,KAZY_SMS_BACKEND="development",KAZY_DEV_OTP=True)
    def test_seed_only_empty_database(self):
        with patch.dict("os.environ",{"KAZY_DEMO_PASSWORD":"test-local-seed-123"}):
            call_command("seed_demo_if_empty")
            self.assertEqual(get_user_model().objects.count(),4)
            self.assertTrue(Category.objects.exists())
            Provider.objects.filter(pk="amelia").update(approved=False)
            u = get_user_model().objects.get(username="+258840000001")
            u.set_password("changed-test-password-123")
            u.save(update_fields=["password"])
            call_command("seed_demo_if_empty")
            self.assertFalse(Provider.objects.get(pk="amelia").approved)
            u.refresh_from_db()
            self.assertTrue(u.check_password("changed-test-password-123"))
            self.assertEqual(get_user_model().objects.count(),4)

    @override_settings(DEBUG=True,KAZY_SMS_BACKEND="disabled",KAZY_DEV_OTP=False)
    def test_seed_refuses_non_sandbox(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo_if_empty")
