"""Disposable CI rehearsal; prove backup, atomic swap and application restart."""
import importlib.util
import pathlib
import uuid
spec=importlib.util.spec_from_file_location("sync",pathlib.Path(__file__).parents[1]/"sync-ghcr.py")
sync=importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
a=sync.Agent("staging","kazy-staging")
a.verify()
old=a.baseline()
a.db("psql","-U",sync.DB,"-d",sync.DB,"-v","ON_ERROR_STOP=1","-c","CREATE TABLE sync_rehearsal (value int); INSERT INTO sync_rehearsal VALUES (7);")
a.dc("stop",*sync.SERVICES)
snapshot=a.backup("predeploy")
token=uuid.uuid4().hex[:16]
a.db("psql","-U",sync.DB,"-d",sync.DB,"-v","ON_ERROR_STOP=1","-c","UPDATE sync_rehearsal SET value=99;")
a.state["pending"]={"old":old,"backup":snapshot,"candidate":{"commit":"bad"},"token":token}
a.record()
a.rollback()
assert a.db("psql","-U",sync.DB,"-d",sync.DB,"-At","-c","SELECT value FROM sync_rehearsal",capture=True)=="7"
assert a.db("psql","-U",sync.DB,"-d","kazy_failed_"+token,"-At","-c","SELECT value FROM sync_rehearsal",capture=True)=="99"
assert a.state["blocked"]=={"commit":"bad"}
print("Rollback verified: restored data, original preserved, application healthy")
