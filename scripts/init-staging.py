"""Creates distinct ignored .env.staging once; never overwrites secrets."""
import secrets
import subprocess
from pathlib import Path
import base64
p=Path(__file__).resolve().parents[1]/".env.staging"
if p.exists():
    raise SystemExit("Existing .env.staging retained; do not overwrite database keys.")
for command in (["docker","volume","ls","-q","--filter","label=com.docker.compose.project=kazy-staging"],
                ["docker","ps","-aq","--filter","label=com.docker.compose.project=kazy-staging"]):
    try:
        existing = subprocess.check_output(command, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        raise SystemExit("Docker unavailable; cannot safely establish that staging is new.")
    if existing:
        raise SystemExit("Existing staging resources detected; recover original .env.staging, never create replacement credentials.")
names = subprocess.check_output(["docker","volume","ls","--format","{{.Name}}"],text=True).splitlines()
if "kazy-staging_kazy_pgdata" in names:
    raise SystemExit("Existing named staging data volume; recover original configuration.")
values={"DJANGO_SECRET_KEY":secrets.token_urlsafe(64),"POSTGRES_PASSWORD":secrets.token_urlsafe(32),
        "KAZY_DOCUMENT_KEY":base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),"KAZY_DEMO_PASSWORD":secrets.token_urlsafe(24),
        "KAZY_WEB_PORT":"8082","KAZY_API_PORT":"8002","KAZY_SEED_DEMO":"1","KAZY_DEV_OTP_COOLDOWN":"0"}
try:
    with p.open("x",encoding="utf-8") as f:
        for k,v in values.items():f.write(f"{k}={v}\n")
    p.chmod(0o600)
except FileExistsError:raise SystemExit("Existing .env.staging retained; do not overwrite database keys.")
print("Created isolated .env.staging; keep private.")
