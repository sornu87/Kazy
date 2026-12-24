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
    def __init__(self, channel, project, root=ROOT):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project):
            raise ValueError("Invalid Compose project")
        if (channel == "staging") != (project == "kazy-staging"):
            raise ValueError("Staging must use kazy-staging; development must not")
        self.root, self.channel, self.project = root, channel, project
        self.directory = root / "local-data" / "ghcr" / project
        self.directory.mkdir(parents=True, exist_ok=True)
        self.state_path = self.directory / "state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}
        self.config = root / (".env.staging" if channel == "staging" else ".env")
        self.compose = ["docker", "compose", "-p", project, "--env-file", str(self.config), "-f", "compose.yaml"]
        if channel == "staging":
            self.compose += ["-f", "compose.staging.yaml"]

    def run(self, *args, capture=False, env=None, **kwargs):
        # No access token or environment contents logged.
        result = subprocess.run(list(args), cwd=self.root, env=env, check=True,
                                text=capture, stdout=subprocess.PIPE if capture else kwargs.pop("stdout", None),
                                **kwargs)
        return result.stdout.strip() if capture else None

    def dc(self, *args, images=None, **kwargs):
        cmd = self.compose.copy()
        env = os.environ.copy()
        if images:
            cmd += ["-f", "compose.ghcr.yaml"]
            env.update(KAZY_API_IMAGE=images["api"], KAZY_WEB_IMAGE=images["web"])
            if "worker" in images:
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

    def verify(self):
        for service in ("db", "api", "worker", "web"):
            cid = self.dc("ps", "-q", service, capture=True)
            if not cid or "\n" in cid:
                raise RuntimeError(f"Expected one running {service} in {self.project}; start original stack first")
            health = self.run("docker", "inspect", "-f", "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}", cid, capture=True)
            if health not in (("running",) if service == "worker" else ("running healthy",)):
                raise RuntimeError(f"{service} not healthy: {health}")
        self.dc("exec", "-T", "web", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/admin/")
        self.dc("exec", "-T", "web", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/api/v1/ready")

    def running_ids(self):
        ids = {}
        for service in SERVICES:
            cid = self.dc("ps", "-q", service, capture=True)
            if not cid or "\n" in cid:
                raise RuntimeError(f"Expected one running {service}")
            ids[service] = self.run("docker", "inspect", "-f", "{{.Image}}", cid, capture=True)
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", ids[service]):
                raise RuntimeError(f"Invalid image ID for {service}")
        return ids

    def expected_ids(self, images):
        expected = {}
        if "worker" in images:
            recorded = images.get("image_ids", {})
            for service in SERVICES:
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
        if self.running_ids() != self.expected_ids(images):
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
        for service in SERVICES:
            old[service] = f"kazy-rollback-{self.project}-{service}:{tag}"
            self.run("docker", "image", "tag", ids[service], old[service])
        self.expected_ids(old)
        return old

    def read_release(self):
        pointer = f"{REGISTRY}-release:{self.channel}"
        self.run("docker", "pull", pointer)
        # Never execute a registry manifest image. Read one JSON file only.
        cid = self.run("docker", "create", "--entrypoint", "/unused", pointer, capture=True)
        try:
            with tempfile.TemporaryDirectory() as td:
                path = Path(td) / "release.json"
                self.run("docker", "cp", f"{cid}:/release.json", str(path))
                if not path.is_file() or path.is_symlink() or path.stat().st_size > 16384:
                    raise ValueError("Invalid release file")
                return validate_release(json.loads(path.read_text(encoding="utf-8")), self.channel)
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
        self.dc("up", "-d", "--no-deps", "--no-build", "--pull", "never", "--wait",
                "--wait-timeout", "180", "worker", "web", images=images)
        self.verify()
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
        self.dc("stop", *SERVICES)
        self.restore(pending)
        self.start(pending["old"])
        self.state.update(current=pending["old"], blocked=pending["candidate"], previous=None, pending=None)
        self.record()
        print("Rollback complete. Failed candidate blocked until new release or explicit retry.", flush=True)

    def deploy(self, candidate):
        self.verify()
        old = self.baseline()
        self.dc("config", "--quiet", images=candidate)
        # Downloads and Compose validation happen before service interruption.
        for service in ("api", "web"):
            self.run("docker", "pull", candidate[service])
        self.dc("stop", *SERVICES)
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rollback", action="store_true")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--retry", action="store_true")
    args = parser.parse_args()
    project = args.project or ("kazy-staging" if args.channel == "staging" else "kazy")
    agent = Agent(args.channel, project)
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
