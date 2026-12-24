import importlib.util
import pathlib
import tempfile
import unittest
from unittest.mock import MagicMock, call
spec = importlib.util.spec_from_file_location("sync", pathlib.Path(__file__).parents[1] / "sync-ghcr.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

def release():
    return {"schema":1,"channel":"development","commit":"a"*40,
            "api":sync.REGISTRY+"-api@sha256:"+"b"*64,
            "web":sync.REGISTRY+"-web@sha256:"+"c"*64}

class SyncTests(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(sync.validate_release(release(),"development")["commit"],"a"*40)
        for change in ({"channel":"staging"},{"commit":"../bad"},{"api":"evil.io/api:latest"},{"web":sync.REGISTRY+"-web:latest"}):
            with self.assertRaises(ValueError):
                sync.validate_release(dict(release(),**change),"development")

    def agent(self, root):
        a=sync.Agent("development","kazy",pathlib.Path(root))
        for name in ("verify","baseline","dc","run","backup","start","restore"):
            setattr(a,name,MagicMock())
        a.baseline.return_value={"api":"local-api","web":"local-web","commit":"old"}
        a.backup.return_value={"file":"verified.dump","sha256":"abc"}
        return a

    def test_deploy_success(self):
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            candidate=sync.validate_release(release(),"development")
            a.deploy(candidate)
            self.assertEqual(a.state["current"],candidate)
            self.assertIsNone(a.state["pending"])
            a.backup.assert_called_once_with("predeploy")

    def test_failure_rollback_and_block(self):
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            candidate=sync.validate_release(release(),"development")
            a.start.side_effect=[RuntimeError("broken candidate"),None]
            with self.assertRaises(RuntimeError):
                a.deploy(candidate)
            self.assertEqual(a.state["blocked"],candidate)
            self.assertEqual(a.state["current"]["commit"],"old")
            a.restore.assert_called_once()
            self.assertEqual(a.start.call_args_list,[call(candidate),call(a.baseline.return_value)])

    def test_backup_failure_does_not_deploy(self):
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            a.backup.side_effect=RuntimeError("disk full")
            with self.assertRaises(RuntimeError):
                a.deploy(sync.validate_release(release(),"development"))
            a.start.assert_called_once_with(a.baseline.return_value)
            a.restore.assert_not_called()

    def test_interrupted_state_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            a.state["pending"]={"test":True}
            with self.assertRaises(RuntimeError):
                a.sync()
            a.verify.assert_not_called()

    def test_project_isolation(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                sync.Agent("development","kazy-staging",pathlib.Path(root))
            with self.assertRaises(ValueError):
                sync.Agent("staging","kazy",pathlib.Path(root))
