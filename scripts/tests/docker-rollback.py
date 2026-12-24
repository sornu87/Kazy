"""Disposable CI rehearsal of legacy adoption, failed deployment and exact rollback."""
import importlib.util
import os
import pathlib
import tempfile
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("sync",pathlib.Path(__file__).parents[1]/"sync-ghcr.py")
sync=importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
def require_fixture():
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("KAZY_DISPOSABLE_REHEARSAL") != os.environ.get("GITHUB_RUN_ID")
            or not os.environ.get("GITHUB_RUN_ID")):
        raise SystemExit("CI-only disposable hosted runner fixture")
    sync.local_docker_host()

def main():
    require_fixture()
    a=sync.Agent("staging","kazy-staging")
    a.compose += ["-f","ci-rehearsal.yaml"]
    a.verify()
    # Confirm marker from the isolated workflow before any mutation.
    for service in ("db", "api", "worker", "web"):
        cid=a.dc("ps","-q",service,capture=True)
        label=a.run("docker","inspect","-f",'{{index .Config.Labels "org.kazy.ci.rehearsal"}}',cid,capture=True)
        assert label==os.environ["GITHUB_RUN_ID"], "Refusing container outside this rehearsal"
    # Force a distinct but functionally identical legacy worker image, even when
    # BuildKit happens to deduplicate independent source builds. Only CI containers
    # are touched. This is the exact condition that previously failed adoption.
    ids=a.running_ids()
    a.run("docker","image","tag",ids["worker"],"kazy-ci-legacy-worker:base")
    with tempfile.TemporaryDirectory() as td:
        dockerfile=pathlib.Path(td)/"Dockerfile"
        dockerfile.write_text("FROM kazy-ci-legacy-worker:base\nLABEL org.kazy.ci.legacy-worker=true\n")
        a.run("docker","build","-t","kazy-ci-legacy-worker:rehearsal",td)
    a.run(*a.compose,"-f","compose.rollback.yaml","up","-d","--no-deps","--no-build",
          "--pull","never","--wait","--wait-timeout","180","worker",
          env=dict(os.environ,KAZY_ROLLBACK_WORKER_IMAGE="kazy-ci-legacy-worker:rehearsal"))
    a.verify()
    ids=a.running_ids()
    assert ids["api"] != ids["worker"], "Rehearsal must exercise separate legacy images"
    db_id=a.dc("ps","-q","db",capture=True)
    a.db("psql","-U",sync.DB,"-d",sync.DB,"-v","ON_ERROR_STOP=1","-c",
         "CREATE TABLE sync_rehearsal (value int); INSERT INTO sync_rehearsal VALUES (7);")
    # Local candidate reuses the already built backend/web to simulate the exact
    # two-image GHCR schema. Only network pull is substituted in this isolated drill.
    # All Docker starts, backup, restoration and database mutations are real.
    candidate={"commit":"b"*40,"api":"kazy-ci-candidate-api:rehearsal","web":"kazy-ci-candidate-web:rehearsal"}
    for service in ("api","web"):
        a.run("docker","image","tag",ids[service],candidate[service])
    a.verified_candidate=candidate.copy()  # synthetic local image fixture only
    real_run=a.run
    real_start=a.start
    def preloaded_run(*args,**kwargs):
        if args[:2]==("docker","pull") and args[2] in (candidate["api"],candidate["web"]):
            return real_run("docker","image","inspect",args[2],stdout=sync.subprocess.DEVNULL)
        return real_run(*args,**kwargs)
    def fail_candidate(images):
        real_start(images)
        if images==candidate:
            assert a.running_ids()["worker"] == a.running_ids()["api"]
            a.db("psql","-U",sync.DB,"-d",sync.DB,"-v","ON_ERROR_STOP=1","-c","UPDATE sync_rehearsal SET value=99;")
            raise RuntimeError("CI injected post-start failure")
    with patch.object(a,"run",side_effect=preloaded_run), patch.object(a,"start",side_effect=fail_candidate):
        try:
            a.deploy(candidate)
        except RuntimeError as exc:
            assert str(exc)=="CI injected post-start failure", str(exc)
        else:
            raise AssertionError("Automatic rollback did not propagate the failure")
    assert a.state["blocked"]==candidate
    assert a.state["pending"] is None
    assert a.running_ids()==ids, "Every original image ID, including the worker, must be restored"
    assert a.dc("ps","-q","db",capture=True)==db_id, "Postgres container must not be recreated"
    assert a.db("psql","-U",sync.DB,"-d",sync.DB,"-At","-c","SELECT value FROM sync_rehearsal",capture=True)=="7"
    quarantines=a.db("psql","-U",sync.DB,"-d","postgres","-At","-c",
                     "SELECT datname FROM pg_database WHERE datname LIKE 'kazy_failed_%'",capture=True).splitlines()
    assert len(quarantines)==1
    assert a.db("psql","-U",sync.DB,"-d",quarantines[0],"-At","-c","SELECT value FROM sync_rehearsal",capture=True)=="99"
    a.verify()
    print("Rollback verified: all three original images, original DB container, restored data and quarantined writes")


if __name__ == "__main__":
    main()
