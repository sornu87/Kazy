"""Postgres custom-format backup and optional restore rehearsal into a newly generated database."""
import argparse
import hashlib
import json
import os
import subprocess
import uuid
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--staging",action="store_true")
parser.add_argument("--verify",action="store_true",help="Restore into a fresh temporary DB, verify tables/counts, then drop only that database")
args=parser.parse_args()
cmd=["docker","compose"]
if args.staging:cmd+=["--project-name","kazy-staging","--env-file",".env.staging","-f","compose.yaml","-f","compose.staging.yaml"]
cmd+=["exec","-T","db"]
def run(*argv,**kw):return subprocess.run(cmd+list(argv),cwd=ROOT,check=True,**kw)
out=ROOT/"local-data"/("staging" if args.staging else "development");out.mkdir(parents=True,exist_ok=True)
stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
path=out/("kazy-"+stamp+".dump")
temp=path.with_suffix(".tmp")
try:
    with temp.open("xb") as f:
        try:os.chmod(temp,0o600)
        except OSError:pass
        run("pg_dump","-U","kazy_dev","-d","kazy_dev","-Fc",stdout=f)
    temp.replace(path)
finally:
    if temp.exists():temp.unlink()
h=hashlib.sha256()
with path.open("rb") as f:
    for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
result={"file":path.name,"sha256":h.hexdigest(),"bytes":path.stat().st_size,"restore_verified":False}
manifest=path.with_suffix(".json")
def save_manifest():
    manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    try:manifest.chmod(0o600)
    except OSError:pass
save_manifest()
# Validate archive, then restore only to unique generated DB; never target dev/staging DB.
with path.open("rb") as f:run("pg_restore","--list",stdin=f,stdout=subprocess.DEVNULL)
if args.verify:
    target="kazy_restore_"+uuid.uuid4().hex
    run("createdb","-U","kazy_dev",target)
    try:
        with path.open("rb") as f:run("pg_restore","--exit-on-error","-U","kazy_dev","-d",target,stdin=f)
        run("psql","-U","kazy_dev","-d",target,"-v","ON_ERROR_STOP=1","-c","SELECT COUNT(*) FROM django_migrations; SELECT COUNT(*) FROM market_booking; SELECT COUNT(*) FROM market_notification;")
        result["restore_verified"]=True;save_manifest()
    finally:run("dropdb","-U","kazy_dev",target)
print(path, "SHA256",h.hexdigest(),"restore verified:",result["restore_verified"])
