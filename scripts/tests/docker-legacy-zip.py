"""CI-only rehearsal using a pinned legacy Git archive and synthetic database."""
import base64
import hashlib
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import textwrap
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[2]
PIN = "b596405d598ba5c3b030eff5085efbbcdc9eeeeb"
PROJECT = "kazy-ci-zip-legacy"
STAGE = "kazy-staging"
spec = importlib.util.spec_from_file_location("sync",ROOT/"scripts/sync-ghcr.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
def require_fixture():
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("KAZY_DISPOSABLE_REHEARSAL") != os.environ.get("GITHUB_RUN_ID")
            or not os.environ.get("GITHUB_RUN_ID")):
        raise SystemExit("CI-only disposable hosted runner fixture")
    sync.local_docker_host()



def run(*args, cwd=ROOT, **kw):
    return subprocess.run(args,cwd=cwd,check=True,**kw)

def empty_project(project):
    for command in (("docker","ps","-aq"),("docker","volume","ls","-q")):
        out=run(*command,"--filter",f"label=com.docker.compose.project={project}",capture_output=True,text=True).stdout
        if out.strip():
            raise RuntimeError(f"Fixture refuses existing project {project}")

def sql(agent, statement, database=sync.DB):
    return agent.db("psql","-U",sync.DB,"-d",database,"-At","-v","ON_ERROR_STOP=1","-c",statement,capture=True)

def mount(agent):
    db=agent.dc("ps","-q","db",capture=True)
    mounts=json.loads(agent.run("docker","inspect","-f","{{json .Mounts}}",db,capture=True))
    return db,next(m["Name"] for m in mounts if m["Destination"]=="/var/lib/postgresql/data")

def django(agent, code):
    agent.dc("exec","-T","api","python","manage.py","shell","-c",textwrap.dedent(code))

def main():
    require_fixture()
    empty_project(PROJECT)
    empty_project(STAGE)
    if (ROOT/".env.staging").exists():
        raise RuntimeError("Fixture refuses pre-existing staging config")
    with tempfile.TemporaryDirectory(prefix="kazy-zip-ci-") as tmp:
        legacy=pathlib.Path(tmp)/"legacy"
        legacy.mkdir()
        archive=pathlib.Path(tmp)/"legacy.tar"
        run("git","archive","--format=tar",f"--output={archive}",PIN)
        run("tar","-xf",str(archive),"-C",str(legacy))
        assert not (legacy/".git").exists(), "must behave as ZIP, not clone"
        env=legacy/".env"
        assert not env.exists()
        # Only fictional/isolated values, never read, copy or print any caller .env.
        env.write_text("\n".join([
            "POSTGRES_PASSWORD=fixture-postgres-not-real",
            "DJANGO_SECRET_KEY=fixture-only-not-real-"+"x"*64,
            "KAZY_DOCUMENT_KEY="+base64.urlsafe_b64encode(b"z"*32).decode(),
            "KAZY_SEED_DEMO=0","KAZY_SMS_BACKEND=disabled","KAZY_DEV_OTP=0",
            "KAZY_SIGNUP_ENABLED=0","KAZY_WEB_PORT=18080","KAZY_API_PORT=18000"
        ])+"\n")
        env_hash=hashlib.sha256(env.read_bytes()).hexdigest()
        # The internal network prevents runtime Internet egress. No worker exists in
        # the legacy Compose definition; keep the old configuration unchanged.
        network=pathlib.Path(tmp)/"network.yaml"
        network.write_text("networks:\n  default:\n    internal: true\n")
        legacy_cmd=["docker","compose","-p",PROJECT,"--env-file",str(env),"-f",str(legacy/"compose.yaml"),"-f",str(network)]
        stage=sync.Agent("staging",STAGE)
        stage.compose += ["-f",str(network)]
        # Stage fixture worker uses disabled push and no real credentials; stage has
        # its own synthetic config and accepts only development OTP.
        fixture_stage=pathlib.Path(tmp)/"stage-fixture.yaml"
        fixture_stage.write_text("services:\n  api:\n    environment:\n      KAZY_SEED_DEMO: '0'\n      KAZY_PUSH_MODE: disabled\n  worker:\n    environment:\n      KAZY_PUSH_MODE: disabled\n    command: [python, -c, 'import time; time.sleep(10**9)']\n")
        stage.compose += ["-f",str(fixture_stage)]
        stage_started=False
        try:
            run(*legacy_cmd,"up","-d","--build","--wait","--wait-timeout","180",cwd=legacy)
            a=sync.Agent("development",PROJECT,env_file=env,adopt_legacy=True)
            a.compose += ["-f",str(network)]
            a.verify()
            a.check_legacy_db()
            old_ids=a.running_ids()
            old_mount=mount(a)
            assert set(old_ids)=={"api","web"}
            old_migrations=sql(a,"SELECT name FROM django_migrations WHERE app='market' ORDER BY name")
            assert "0003_reset_legacy_identity" in old_migrations and "0004_" not in old_migrations
            django(a,'''
    from django.contrib.auth import get_user_model
    from market.models import Profile, Category, Service, Provider, Quote, Booking, Verification, VerificationDocument
    from django.conf import settings
    from django.utils import timezone
    from datetime import timedelta
    from cryptography.fernet import Fernet
    U=get_user_model()
    client=U.objects.create_user(username="fixture-client",first_name="Synthetic")
    pro=U.objects.create_user(username="fixture-provider",first_name="Synthetic provider")
    Profile.objects.create(user=client,role="client")
    Profile.objects.create(user=pro,role="provider")
    c=Category.objects.create(id="fixture-category",name="Synthetic category",image="")
    s=Service.objects.create(id="fixture-service",category=c,name="Synthetic",rate_minor=10000)
    p=Provider.objects.create(id="fixture-provider",user=pro,name="Synthetic",description="Fake",image="",thumb="")
    q=Quote.objects.create(client=client,service=s,provider=p,hours=2,rate_minor=10000,total_minor=20000,expires_at=timezone.now()+timedelta(hours=1))
    Booking.objects.create(client=client,provider=p,quote=q,address="Synthetic address",notes="before migration",starts_at=timezone.now()+timedelta(days=1),ends_at=timezone.now()+timedelta(days=1,hours=2),method="cash",idempotency_key="fixture-booking")
    v=Verification.objects.create(provider=p)
    VerificationDocument.objects.create(verification=v,kind="BI",media_type="application/pdf",encrypted=Fernet(settings.KAZY_DOCUMENT_KEY.encode()).encrypt(b"synthetic document"))
    ''')
            # Build current candidate without changing any running legacy service.
            candidate={"commit":"c"*40,"api":"kazy-ci-zip-api:current","web":"kazy-ci-zip-web:current"}
            run("docker","build","-t",candidate["api"],str(ROOT/"backend"))
            run("docker","build","-t",candidate["web"],"-f","mobile-app/Dockerfile","--target","web",".")
            a.verified_candidate=candidate.copy()  # synthetic CI image fixture only
            real_run=a.run
            real_start=a.start
            def preloaded(*args,**kwargs):
                if args[:2]==("docker","pull") and args[2] in (candidate["api"],candidate["web"]):
                    return real_run("docker","image","inspect",args[2],stdout=subprocess.DEVNULL)
                return real_run(*args,**kwargs)
            def fail_after_migrations(images):
                real_start(images)
                if images==candidate:
                    assert set(a.running_ids(sync.SERVICES))=={"api","web","worker"}
                    assert sql(a,"SELECT COUNT(*) FROM django_migrations WHERE app='market' AND name LIKE '0006_%'")=="1"
                    assert sql(a,"SELECT notes FROM market_booking WHERE idempotency_key='fixture-booking'")=="before migration"
                    assert sql(a,"SELECT total_minor FROM market_quote")=="20000"
                    django(a,'''
    from django.conf import settings
    from market.models import VerificationDocument
    from cryptography.fernet import Fernet
    assert settings.KAZY_PUSH_MODE=="disabled"
    assert settings.KAZY_SMS_BACKEND=="disabled"
    assert not settings.KAZY_FINANCE_SANDBOX
    assert Fernet(settings.KAZY_DOCUMENT_KEY.encode()).decrypt(bytes(VerificationDocument.objects.get().encrypted))==b"synthetic document"
    ''')
                    worker=a.dc("ps","-q","worker",capture=True)
                    assert "time.sleep" in a.run("docker","inspect","-f","{{json .Config.Cmd}}",worker,capture=True)
                    sql(a,"UPDATE market_booking SET notes='after migration' WHERE idempotency_key='fixture-booking'")
                    raise RuntimeError("CI injected after legacy migration")
            with patch.object(a,"run",side_effect=preloaded),patch.object(a,"start",side_effect=fail_after_migrations):
                try:
                    a.deploy(candidate)
                except RuntimeError as exc:
                    assert str(exc)=="CI injected after legacy migration",str(exc)
                else:
                    raise AssertionError("expected automatic rollback")
            assert a.state["blocked"]==candidate and not a.state["pending"]
            assert a.dc("ps","-a","-q","worker",capture=True)==""
            assert a.running_ids()==old_ids
            assert mount(a)==old_mount
            assert sql(a,"SELECT name FROM django_migrations WHERE app='market' ORDER BY name")==old_migrations
            assert sql(a,"SELECT notes FROM market_booking WHERE idempotency_key='fixture-booking'")=="before migration"
            assert sql(a,"SELECT to_regclass('public.market_payment')")==""
            failed=sql(a,"SELECT datname FROM pg_database WHERE datname LIKE 'kazy_failed_%'")
            assert failed.startswith("kazy_failed_") and "\n" not in failed
            assert sql(a,"SELECT notes FROM market_booking WHERE idempotency_key='fixture-booking'",failed)=="after migration"
            assert hashlib.sha256(env.read_bytes()).hexdigest()==env_hash
            django(a,'''
    from django.conf import settings
    from market.models import VerificationDocument
    from cryptography.fernet import Fernet
    assert Fernet(settings.KAZY_DOCUMENT_KEY.encode()).decrypt(bytes(VerificationDocument.objects.get().encrypted))==b"synthetic document"
    ''')
            print("PASS ZIP legacy: schema upgraded then rolled back, exact images, no worker, same PostgreSQL volume, synthetic booking/document and env preserved",flush=True)
            # Fresh Staging: no dev dump is ever used as seed. Real init code refuses
            # an existing project; disposable CI configuration never leaves the runner.
            run(sys.executable,"scripts/init-staging.py")
            stage_started=True
            stage.dc("up","-d","--build","--wait","--wait-timeout","180")
            stage.verify()
            assert mount(stage)[1]!=old_mount[1]
            assert sql(stage,"SELECT COUNT(*) FROM market_booking")== "0"
            assert sql(stage,"SELECT COUNT(*) FROM django_migrations WHERE app='market' AND name LIKE '0006_%'")=="1"
            assert sql(a,"SELECT notes FROM market_booking WHERE idempotency_key='fixture-booking'")=="before migration"
            before=hashlib.sha256((ROOT/".env.staging").read_bytes()).hexdigest()
            assert subprocess.run([sys.executable,"scripts/init-staging.py"],cwd=ROOT).returncode!=0
            assert hashlib.sha256((ROOT/".env.staging").read_bytes()).hexdigest()==before
            # Missing config + existing volume must also fail, not silently create keys.
            stage_env=ROOT/".env.staging"
            held=pathlib.Path(tmp)/"existing-stage-fixture.env"
            stage_env.rename(held)
            try:
                assert subprocess.run([sys.executable,"scripts/init-staging.py"],cwd=ROOT).returncode!=0
                assert not stage_env.exists()
            finally:
                held.rename(stage_env)
            print("PASS fresh Staging: isolated volume, empty bookings, current schema, no replacement keys",flush=True)
        finally:
            # Explicitly limited to two dedicated disposable CI projects.
            if stage_started:
                stage.dc("down","-v")
            run(*legacy_cmd,"down","-v",cwd=legacy)


if __name__ == "__main__":
    main()
