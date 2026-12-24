"""Creates distinct ignored .env.staging once; never overwrites secrets."""
import secrets
from pathlib import Path
import base64
p=Path(__file__).resolve().parents[1]/".env.staging"
values={"DJANGO_SECRET_KEY":secrets.token_urlsafe(64),"POSTGRES_PASSWORD":secrets.token_urlsafe(32),
        "KAZY_DOCUMENT_KEY":base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),"KAZY_DEMO_PASSWORD":secrets.token_urlsafe(24),
        "KAZY_WEB_PORT":"8082","KAZY_API_PORT":"8002","KAZY_SEED_DEMO":"1","KAZY_DEV_OTP_COOLDOWN":"0"}
try:
    with p.open("x",encoding="utf-8") as f:
        for k,v in values.items():f.write(f"{k}={v}\n")
    p.chmod(0o600)
except FileExistsError:raise SystemExit("Existing .env.staging retained; do not overwrite database keys.")
print("Created isolated .env.staging; keep private.")
