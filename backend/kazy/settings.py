"""Development-only configuration. Production settings are intentionally not provided."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-development-only-not-for-production")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
KAZY_ENV = os.environ.get("KAZY_ENV","development")
KAZY_STAGING = KAZY_ENV=="staging"
if KAZY_STAGING and (DEBUG or len(SECRET_KEY)<50 or SECRET_KEY.startswith("local-development") or os.environ.get("KAZY_SMS_BACKEND")!="development"):
    raise ValueError("Staging requires DEBUG=0, unique strong secret and simulated SMS.")
KAZY_SIGNUP_ENABLED = os.environ.get("KAZY_SIGNUP_ENABLED", "1") == "1"
KAZY_SMS_BACKEND = os.environ.get("KAZY_SMS_BACKEND", "disabled")
KAZY_DEV_OTP = (DEBUG or KAZY_STAGING) and os.environ.get("KAZY_DEV_OTP", "0") == "1"
KAZY_OTP_COOLDOWN = int(os.environ.get("KAZY_DEV_OTP_COOLDOWN", "60")) if KAZY_DEV_OTP and KAZY_SMS_BACKEND=="development" else 60
KAZY_DOCUMENT_KEY = os.environ.get("KAZY_DOCUMENT_KEY", "")
DATA_UPLOAD_MAX_MEMORY_SIZE = 3 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 3 * 1024 * 1024
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "no-referrer"
if KAZY_SMS_BACKEND=="twilio" and (len(SECRET_KEY)<50 or SECRET_KEY.startswith("local-development")):
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured("Real SMS requires a strong secret.")
if not DEBUG:
    from django.core.exceptions import ImproperlyConfigured
    if len(SECRET_KEY)<50 or SECRET_KEY.startswith("local-development") or (KAZY_SMS_BACKEND=="development" and not KAZY_STAGING):
        raise ImproperlyConfigured("Production requires a strong secret and non-development SMS backend.")
    SECURE_SSL_REDIRECT = not KAZY_STAGING
    SECURE_HSTS_SECONDS = 0 if KAZY_STAGING else 86400
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
if KAZY_STAGING and not set(ALLOWED_HOSTS)<= {"localhost","127.0.0.1","testserver"}:
    raise ValueError("Staging is loopback-only.")
CORS_ALLOWED_ORIGINS = [x for x in os.environ.get("KAZY_CORS_ORIGINS", "http://localhost:8081,http://127.0.0.1:8081").split(",") if x]
CORS_ALLOW_HEADERS = ["accept", "authorization", "content-type", "idempotency-key"]
ROOT_URLCONF = "kazy.urls"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "market",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
        
    }
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "market.middleware.ApiPrivacyHeaders",
    "market.monitoring.RequestMetrics",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
if os.environ.get("POSTGRES_HOST"):
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.environ["POSTGRES_HOST"],
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "NAME": os.environ.get("POSTGRES_DB", "kazy_dev"),
        "USER": os.environ.get("POSTGRES_USER", "kazy_dev"),
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
    }
TIME_ZONE = "Africa/Maputo"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["market.security.BearerAuthentication"],
    "NUM_PROXIES": 0,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle", "rest_framework.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"auth": "40/minute", "anon": "60/minute", "user": "180/minute"},
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME":"django.contrib.auth.password_validation.MinimumLengthValidator","OPTIONS":{"min_length":10}},
    {"NAME":"django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME":"django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# No external financial calls; only explicit development sandbox and provisional commission.
KAZY_FINANCE_SANDBOX = (DEBUG or KAZY_STAGING) and os.environ.get("KAZY_FINANCE_SANDBOX","0")=="1"
KAZY_COMMISSION_BPS = int(os.environ.get("KAZY_COMMISSION_BPS","1000"))
if not 0 <= KAZY_COMMISSION_BPS <= 10000:
    raise ValueError("KAZY_COMMISSION_BPS must be 0..10000")

# disabled: inbox only; sandbox: synthetic tickets; expo: explicit authorized real test devices.
KAZY_PUSH_MODE = os.environ.get("KAZY_PUSH_MODE","sandbox")
if KAZY_PUSH_MODE not in ("disabled","sandbox","expo"):
    raise ValueError("Invalid KAZY_PUSH_MODE")
KAZY_EXPO_ACCESS_TOKEN = os.environ.get("KAZY_EXPO_ACCESS_TOKEN","")
if KAZY_PUSH_MODE=="expo" and not KAZY_EXPO_ACCESS_TOKEN:
    raise ValueError("Expo push requires an access token and authorized test project.")

if KAZY_STAGING and KAZY_PUSH_MODE not in ("disabled","sandbox"):raise ValueError("Staging forbids live push.")
