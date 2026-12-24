"""Fail-closed static invariants. Not a substitute for incident clearance."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        for ref in re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", path.read_text(), re.M):
            if not ref.startswith("./") and not re.fullmatch(r"[^@]+@[0-9a-f]{40}", ref):
                raise SystemExit(f"Unpinned external action in {path.name}")
    for name in ("backend/Dockerfile", "mobile-app/Dockerfile"):
        for image in re.findall(r"^FROM\s+(\S+)", (ROOT / name).read_text(), re.M):
            if not re.search(r"@sha256:[0-9a-f]{64}$", image):
                raise SystemExit(f"Unpinned base in {name}")
    for name in ("backend/Dockerfile", "mobile-app/Dockerfile"):
        content = (ROOT / name).read_text()
        if re.search(r"apk\s+.*--allow-untrusted", content):
            raise SystemExit("Untrusted APK packages forbidden")
    release = (ROOT / ".github/workflows/ghcr-release.yml").read_text()
    for target in ("api", "web"):
        body = release.split(f"      - name: Scan {target} image by immutable digest\n", 1)[1].split("\n      - name:", 1)[0]
        for required in ("severity: HIGH,CRITICAL", "exit-code: '1'", "scanners: vuln,secret", "ignore-unfixed: false"):
            if required not in body:
                raise SystemExit(f"Release scan gate weakened for {target}: {required}")
    if not (ROOT / "backend/requirements-alpine.lock").is_file():
        raise SystemExit("Musl lock is mandatory")
    for name in ("README.md", "docs/16-local-docker-devops.md"):
        if re.search(r"-ExecutionPolicy\s+Bypass", (ROOT / name).read_text(), re.I):
            raise SystemExit(f"Unsafe execution guidance in {name}")
    for name in ("scripts/install-ghcr-sync.ps1", "scripts/run-ghcr-sync.ps1"):
        if re.search(r"\bRegister-ScheduledTask\b", (ROOT / name).read_text(), re.I):
            raise SystemExit("Unattended registration is suspended")
    subprocess.run(["git", "diff", "--check", "HEAD^", "HEAD"], cwd=ROOT, check=True)
    print("Security invariants verified. Malware incident remains open.")


if __name__ == "__main__":
    main()
