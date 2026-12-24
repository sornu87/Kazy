"""Static checks for safe default local Compose design. Real validation runs in CI."""
from pathlib import Path
import yaml
root = Path(__file__).resolve().parents[1]
c = yaml.safe_load((root / "compose.yaml").read_text())
services = c["services"]
assert set(services) == {"db", "api", "web", "worker"}
assert "ports" not in services["db"]
for name in ["api", "web"]:
    assert all(str(p).startswith("127.0.0.1:") for p in services[name]["ports"])
    assert "healthcheck" in services[name]
assert services["api"]["depends_on"]["db"]["condition"] == "service_healthy"
assert services["web"]["depends_on"]["api"]["condition"] == "service_healthy"
assert "kazy_pgdata:/var/lib/postgresql/data" in services["db"]["volumes"]
assert services["api"]["environment"]["KAZY_SMS_BACKEND"] == "${KAZY_SMS_BACKEND:-disabled}"
assert services["api"]["environment"]["KAZY_DEV_OTP"] == "${KAZY_DEV_OTP:-0}"
assert services["api"]["environment"]["KAZY_SEED_DEMO"] == "${KAZY_SEED_DEMO:-0}"
assert "EXPO_PUBLIC_API_URL=/api/v1" in (root / "mobile-app/Dockerfile").read_text()
assert services["web"]["build"]["context"] == "."
assert services["web"]["build"]["dockerfile"] == "mobile-app/Dockerfile"
assert "Content-Security-Policy" in (root / "mobile-app/nginx.conf").read_text()
assert "admin-portal/index.html" in (root / "mobile-app/Dockerfile").read_text()
print("PASS: loopback bindings, persistent volume, readiness, explicit sandbox and same-origin web build.")
stage = yaml.safe_load((root / "compose.staging.yaml").read_text())["services"]
for name in ("api","worker"):
    assert stage[name]["environment"]["DJANGO_DEBUG"] == "0"
    assert stage[name]["environment"]["KAZY_PUSH_MODE"] == "sandbox"
    assert stage[name]["environment"]["KAZY_ENV"] == "staging"
assert services["worker"]["depends_on"]["api"]["condition"] == "service_healthy"
print("PASS: worker and loopback-only staging overrides.")

release = yaml.safe_load((root / "compose.ghcr.yaml").read_text())["services"]
assert release["api"]["image"] == release["worker"]["image"]
assert all(release[name]["pull_policy"] == "never" for name in ("api","worker","web"))
rollback = yaml.safe_load((root / "compose.rollback.yaml").read_text())["services"]
assert set(rollback) == {"worker"}
assert rollback["worker"]["pull_policy"] == "never"
assert "KAZY_ROLLBACK_WORKER_IMAGE" in rollback["worker"]["image"]
print("PASS: shared release backend digest; separate local rollback overlay.")
