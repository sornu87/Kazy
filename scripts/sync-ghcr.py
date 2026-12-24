"""Local-only, pull-based GHCR deployment for existing Kazy Compose stacks."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "ghcr.io/sornu87/kazy"
SERVICES = ("web", "worker", "api")
DB = "kazy_dev"


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def validate_release(data, channel):
    if not isinstance(data, dict) or data.get("schema") != 1 or data.get("channel") != channel:
        raise ValueError("Invalid release schema/channel")
    if not re.fullmatch(r"[0-9a-f]{40}", str(data.get("commit", ""))):
        raise ValueError("Invalid commit")
    for service in ("api", "web"):
        if not re.fullmatch(re.escape(REGISTRY + "-" + service + "@sha256:") + r"[0-9a-f]{64}", str(data.get(service, ""))):
            raise ValueError("Invalid immutable image reference")
    if set(data) != {"schema", "channel", "commit", "api", "web"}:
        raise ValueError("Unexpected release fields; worker must share the API image")
    return {key: data[key] for key in ("commit", "api", "web")}


class Agent:
    def __init__(self, channel, project, root=ROOT, *, env_file=None, adopt_legacy=False):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project):
            raise ValueError("Invalid Compose project")
        if (channel == "staging") != (project == "kazy-staging"):
            raise ValueError("Staging must use kazy-staging; development must not")
        if adopt_legacy and channel != "development":
            raise ValueError("Legacy adoption is only supported for Development")
        self.root, self.channel, self.project = root, channel, project
        self.adopt_legacy = adopt_legacy
        self.directory = root / "local-data" / "ghcr" / project
        self.directory.mkdir(parents=True, exist_ok=True)
        self.state_path = self.directory / "state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}
        self.config = Path(env_file).resolve() if env_file else root / (".env.staging" if channel == "staging" else ".env")
        if channel == "staging" and env_file:
            raise ValueError("Staging must use its own .env.staging")
        self.compose = ["docker", "compose", "-p", project, "--env-file", str(self.config), "-f", "compose.yaml"]
        if channel == "staging":
            self.compose += ["-f", "compose.staging.yaml"]

    def adoption_mode(self):
        return self.adopt_legacy or self.state.get("adoption_quarantine", False)

    def topology(self, images=None):
        if images and "image_ids" in images:
            return tuple(s for s in SERVICES if s in images["image_ids"])
        return SERVICES

    def current_topology(self):
        if self.state.get("current"):
            return self.topology(self.state["current"])
        if self.adoption_mode() and not self.dc("ps", "-a", "-q", "worker", capture=True):
            return ("web", "api")
        return SERVICES

    def run(self, *args, capture=False, env=None, **kwargs):
        # No access token or environment contents logged.
        result = subprocess.run(list(args), cwd=self.root, env=env, check=True,
                                text=capture, stdout=subprocess.PIPE if capture else kwargs.pop("stdout", None),
                                **kwargs)
        return result.stdout.strip() if capture else None

    def dc(self, *args, images=None, **kwargs):
        cmd = self.compose.copy()
        # Explicit env file is authoritative; inherited variables must not
        # override its database/document keys or select a different project.
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("KAZY_", "DJANGO_", "POSTGRES_", "TWILIO_", "COMPOSE_"))}
        if self.adoption_mode():
            cmd += ["-f", "compose.adoption.yaml"]
        if images:
            cmd += ["-f", "compose.ghcr.yaml"]
            env.update(KAZY_API_IMAGE=images["api"], KAZY_WEB_IMAGE=images["web"])
            if "image_ids" in images and "worker" in images:
                # Only persisted, individually verified local baseline references can
                # reach this overlay; registry manifests cannot specify a worker.
                self.expected_ids(images)
                cmd += ["-f", "compose.rollback.yaml"]
                env["KAZY_ROLLBACK_WORKER_IMAGE"] = images["worker"]
        return self.run(*cmd, *args, env=env, **kwargs)

    def db(self, *args, **kwargs):
        return self.dc("exec", "-T", "db", *args, **kwargs)

    def record(self):
        save(self.state_path, self.state)

    def verify(self, topology=None):
        topology = self.current_topology() if topology is None else topology
        if "worker" not in topology and self.dc("ps", "-a", "-q", "worker", capture=True):
            raise RuntimeError("Unexpected worker container in legacy topology")
        for service in ("db", *topology):
            cid = self.dc("ps", "-q", service, capture=True)
            if not cid or "\n" in cid:
                raise RuntimeError(f"Expected one running {service} in {self.project}; start original stack first")
            health = self.run("docker", "inspect", "-f", "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}", cid, capture=True)
            if health not in (("running",) if service == "worker" else ("running healthy",)):
                raise RuntimeError(f"{service} not healthy: {health}")
        self.dc("exec", "-T", "web", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/")
        if "worker" in topology:
            self.dc("exec", "-T", "web", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/admin/")
        self.dc("exec", "-T", "web", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/api/v1/ready")

    def running_ids(self, topology=None):
        ids = {}
        for service in (topology if topology is not None else self.current_topology()):
            cid = self.dc("ps", "-q", service, capture=True)
            if not cid or "\n" in cid:
                raise RuntimeError(f"Expected one running {service}")
            ids[service] = self.run("docker", "inspect", "-f", "{{.Image}}", cid, capture=True)
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", ids[service]):
                raise RuntimeError(f"Invalid image ID for {service}")
        return ids

    def expected_ids(self, images):
        expected = {}
        if "image_ids" in images:
            recorded = images["image_ids"]
            if set(recorded) not in ({"api", "web"}, {"api", "worker", "web"}):
                raise RuntimeError("Invalid recorded topology")
            for service in self.topology(images):
                ref = images[service]
                if not re.fullmatch(r"kazy-rollback-" + re.escape(self.project) + "-" + service
                                    + r":[a-z0-9-]+", ref):
                    raise RuntimeError("Invalid local rollback reference")
                if not re.fullmatch(r"sha256:[a-f0-9]{64}", str(recorded.get(service, ""))):
                    raise RuntimeError("Missing immutable rollback image ID")
                expected[service] = self.run("docker", "image", "inspect", "-f", "{{.Id}}", ref, capture=True)
                if expected[service] != recorded[service]:
                    raise RuntimeError(f"Rollback image changed: {service}")
        else:
            expected["api"] = self.run("docker", "image", "inspect", "-f", "{{.Id}}", images["api"], capture=True)
            expected["web"] = self.run("docker", "image", "inspect", "-f", "{{.Id}}", images["web"], capture=True)
            expected["worker"] = expected["api"]
        return expected

    def assert_running_images(self, images):
        if self.running_ids(self.topology(images)) != self.expected_ids(images):
            raise RuntimeError("Running images differ from recorded deployment; reconcile before continuing")

    def baseline(self):
        ids = self.running_ids()
        current = self.state.get("current")
        # First adoption may legitimately have two separate source builds. Once
        # managed, refuse drift; a GHCR release must share the API image.
        if current and ids != self.expected_ids(current):
            raise RuntimeError("Running images differ from recorded deployment; reconcile before adoption")
        tag = stamp().lower()
        old = {"commit": (current or {}).get("commit", "local-baseline"), "image_ids": ids}
        for service in ids:
            old[service] = f"kazy-rollback-{self.project}-{service}:{tag}"
            self.run("docker", "image", "tag", ids[service], old[service])
        self.expected_ids(old)
        return old

    def read_release(self, channel=None):
        # The preview channel is read only by the CI verification step; the CLI
        # accepts solely the permanent Development/Staging channels.
        channel = channel or self.channel
        pointer = f"{REGISTRY}-release:{channel}"
        self.run("docker", "pull", pointer)
        # Never execute a registry manifest image. Read one JSON file only.
        cid = self.run("docker", "create", "--entrypoint", "/unused", pointer, capture=True)
        try:
            with tempfile.TemporaryDirectory() as td:
                path = Path(td) / "release.json"
                self.run("docker", "cp", f"{cid}:/release.json", str(path))
                if not path.is_file() or path.is_symlink() or path.stat().st_size > 16384:
                    raise ValueError("Invalid release file")
                return validate_release(json.loads(path.read_text(encoding="utf-8")), channel)
        finally:
            self.run("docker", "rm", cid)

    def backup(self, kind):
        path = self.directory / f"{kind}-{stamp()}.dump"
        tmp = path.with_suffix(".partial")
        try:
            with tmp.open("xb") as stream:
                self.db("pg_dump", "-U", DB, "-d", DB, "-Fc", stdout=stream)
            tmp.replace(path)
            with path.open("rb") as stream:
                self.db("pg_restore", "--list", stdin=stream, stdout=subprocess.DEVNULL)
            meta = {"file": path.name, "sha256": digest(path), "bytes": path.stat().st_size}
            save(path.with_suffix(".json"), meta)
            print(f"Backup: {path} SHA256={meta['sha256']}", flush=True)
            return meta
        finally:
            if tmp.exists():
                tmp.unlink()

    def restore(self, pending):
        """Restore into new DB; atomically swap names, preserving failed DB."""
        meta = pending["backup"]
        path = self.directory / meta["file"]
        if (path.parent != self.directory or path.is_symlink()
                or path.stat().st_size != meta["bytes"] or digest(path) != meta["sha256"]):
            raise RuntimeError("Backup checksum mismatch")
        token = pending["token"]
        if not re.fullmatch(r"[a-f0-9]{16}", token):
            raise ValueError("Invalid rollback token")
        recovery, quarantine = "kazy_restore_" + token, "kazy_failed_" + token
        names = self.db("psql", "-U", DB, "-d", "postgres", "-At", "-v", "ON_ERROR_STOP=1",
                        "-c", "SELECT datname FROM pg_database", capture=True).splitlines()
        if quarantine in names:
            if DB not in names or recovery in names:
                raise RuntimeError("Unexpected interrupted database swap; manual recovery required")
            print(f"Recovery already swapped; original preserved as {quarantine}")
            return
        if recovery in names:
            # Only our own recovery database, uniquely named by the persisted transaction.
            self.db("dropdb", "-U", DB, recovery)
        self.db("createdb", "-U", DB, recovery)
        with path.open("rb") as stream:
            self.db("pg_restore", "--exit-on-error", "-U", DB, "-d", recovery, stdin=stream)
        self.db("psql", "-U", DB, "-d", recovery, "-v", "ON_ERROR_STOP=1", "-c",
                "SELECT COUNT(*) FROM django_migrations; SELECT COUNT(*) FROM market_booking;")
        # No forced disconnection: concurrent external sessions cause safe failure.
        sql = f'BEGIN; ALTER DATABASE {DB} RENAME TO {quarantine}; ALTER DATABASE {recovery} RENAME TO {DB}; COMMIT;'
        self.db("psql", "-U", DB, "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-c", sql)
        print(f"Original database retained as {quarantine}", flush=True)

    def start(self, images):
        # Validate all old references before restarting; tags cannot silently drift.
        self.expected_ids(images)
        # Never recreate DB or pull a mutable Postgres tag during deployment.
        self.dc("up", "-d", "--no-deps", "--no-build", "--pull", "never", "--wait",
                "--wait-timeout", "180", "api", images=images)
        topology = self.topology(images)
        remaining = [s for s in topology if s != "api"]
        self.dc("up", "-d", "--no-deps", "--no-build", "--pull", "never", "--wait",
                "--wait-timeout", "180", *remaining, images=images)
        self.verify(topology)
        self.assert_running_images(images)

    def rollback(self):
        pending = self.state.get("pending")
        if not pending:
            old = self.state.get("previous")
            if not old:
                raise RuntimeError("No previous deployment to restore")
            # Explicit manual rollback may revert data; preserve current database in quarantine.
            pending = dict(old, candidate=self.state["current"])
            self.state["pending"] = pending
            self.record()
        # Fail before any data change if rollback images are missing or retagged.
        self.expected_ids(pending["old"])
        self.stop_writers()
        if "worker" not in self.topology(pending["old"]):
            # Remove only the newly introduced stateless worker; never remove
            # volumes, DB, or an originally existing worker.
            if self.dc("ps", "-a", "-q", "worker", capture=True):
                self.dc("rm", "-f", "worker")
        self.restore(pending)
        self.start(pending["old"])
        self.state.update(current=pending["old"], blocked=pending["candidate"], previous=None, pending=None)
        self.record()
        print("Rollback complete. Failed candidate blocked until new release or explicit retry.", flush=True)

    def stop_writers(self):
        existing = [s for s in SERVICES if self.dc("ps", "-a", "-q", s, capture=True)]
        if existing:
            self.dc("stop", *existing)

    def check_legacy_db(self):
        # Inspect only non-secret Docker metadata, no compose config dump or env.
        cid = self.dc("ps", "-q", "db", capture=True)
        mounts = json.loads(self.run("docker", "inspect", "-f", "{{json .Mounts}}", cid, capture=True))
        data = [m for m in mounts if m.get("Destination") == "/var/lib/postgresql/data"]
        if len(data) != 1 or data[0].get("Type") != "volume":
            raise RuntimeError("Expected existing named PostgreSQL volume")
        name = data[0]["Name"]
        labels = json.loads(self.run("docker", "volume", "inspect", "-f", "{{json .Labels}}", name, capture=True))
        if (labels or {}).get("com.docker.compose.project") != self.project or (labels or {}).get("com.docker.compose.volume") != "kazy_pgdata":
            raise RuntimeError("Existing volume is not the selected project's kazy_pgdata")
        version = self.db("psql", "-U", DB, "-d", DB, "-At", "-c", "SHOW server_version_num", capture=True)
        if not 160000 <= int(version) < 170000:
            raise RuntimeError("Legacy adoption requires PostgreSQL 16")

    def deploy(self, candidate):
        self.verify()
        if self.adopt_legacy and not self.state.get("current"):
            if self.current_topology() != ("web", "api"):
                raise RuntimeError("Explicit ZIP adoption requires db/api/web and no existing worker")
            self.check_legacy_db()
            self.state["adoption_quarantine"] = True
            self.record()
        old = self.baseline()
        self.dc("config", "--quiet", images=candidate)
        # Downloads and Compose validation happen before service interruption.
        for service in ("api", "web"):
            self.run("docker", "pull", candidate[service])
        self.stop_writers()
        try:
            backup = self.backup("predeploy")
        except Exception:
            self.start(old)
            raise
        pending = {"old": old, "backup": backup, "candidate": candidate, "token": uuid.uuid4().hex[:16]}
        self.state["pending"] = pending
        self.record()
        try:
            self.start(candidate)
        except Exception:
            print("Deployment failed; restoring previous images and database", flush=True)
            self.rollback()
            raise
        self.state.update(current=candidate, previous=pending, pending=None, blocked=None)
        self.record()
        print(f"Deployed {candidate['commit']} to {self.channel}", flush=True)

    def sync(self, retry=False):
        if self.state.get("pending"):
            raise RuntimeError("Interrupted deployment/rollback. Run --rollback after inspection.")
        self.verify()
        if self.state.get("current"):
            self.assert_running_images(self.state["current"])
        day = datetime.now(timezone.utc).date().isoformat()
        if self.state.get("backup_day") != day:
            self.backup("daily")
            self.state["backup_day"] = day
            self.record()
        candidate = self.read_release()
        if candidate == self.state.get("current"):
            print("Already current")
            return
        if not retry and candidate == self.state.get("blocked"):
            print("Candidate blocked after rollback; awaiting next release")
            return
        self.deploy(candidate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", required=True, choices=("development", "staging"))
    parser.add_argument("--project")
    parser.add_argument("--env-file", help="Existing local ZIP .env path; never copied or printed")
    parser.add_argument("--adopt-legacy", action="store_true", help="Explicit one-time db/api/web ZIP adoption with integrations disabled")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rollback", action="store_true")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--retry", action="store_true")
    args = parser.parse_args()
    project = args.project or ("kazy-staging" if args.channel == "staging" else "kazy")
    if args.adopt_legacy and (not args.project or not args.env_file):
        parser.error("--adopt-legacy requires explicit --project and --env-file")
    agent = Agent(args.channel, project, env_file=args.env_file, adopt_legacy=args.adopt_legacy)
    if not agent.config.is_file():
        raise RuntimeError("Missing original environment file; initialise the original stack first")
    lock = agent.directory / "sync.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError("Another sync running, or stale lock after crash; inspect before removing it")
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(str(os.getpid()))
        # Read state only after acquiring the lock.
        agent.state = json.loads(agent.state_path.read_text()) if agent.state_path.exists() else {}
        if args.status:
            print(json.dumps(agent.state, indent=2))
            agent.verify()
            if args.adopt_legacy and not agent.state.get("current"):
                agent.check_legacy_db()
        elif args.rollback:
            agent.rollback()
        else:
            agent.sync(args.retry)
    finally:
        lock.unlink()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Kazy sync error: {exc}", file=sys.stderr)
        sys.exit(1)
