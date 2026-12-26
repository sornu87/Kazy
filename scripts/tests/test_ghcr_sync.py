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
    def test_unverified_candidate_fails_before_docker(self):
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            a.verified_candidate=None
            with self.assertRaisesRegex(RuntimeError,"provenance"):
                a.deploy(sync.validate_release(release(),"development"))
            a.verify.assert_not_called()

    def test_manual_sha_required_before_network(self):
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            with self.assertRaisesRegex(ValueError,"reviewed"):
                a.read_release()
            a.run.assert_not_called()

    def test_remote_context_rejected(self):
        from unittest.mock import patch
        with patch.dict(sync.os.environ, {"DOCKER_HOST":"tcp://example.invalid:2375"}):
            with self.assertRaisesRegex(RuntimeError,"overrides"):
                sync.local_docker_host()

    def test_untrusted_attestation_never_creates_container(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            a.run=MagicMock(side_effect=[None, json.dumps([sync.REGISTRY+"-release@sha256:"+"d"*64])])
            a.verify_attestation=MagicMock(side_effect=RuntimeError("unsigned"))
            with self.assertRaisesRegex(RuntimeError,"unsigned"):
                a.read_release(approved_commit="a"*40)
            self.assertEqual(a.run.call_count,2)
            self.assertFalse(any(c.args[:2] == ("docker","create") for c in a.run.call_args_list))

    def test_manifest(self):
        self.assertEqual(sync.validate_release(release(),"development")["commit"],"a"*40)
        for change in ({"channel":"staging"},{"commit":"../bad"},{"api":"evil.io/api:latest"},{"web":sync.REGISTRY+"-web:latest"},{"worker":"evil.io/worker:latest"}):
            with self.assertRaises(ValueError):
                sync.validate_release(dict(release(),**change),"development")

    def agent(self, root):
        a=sync.Agent("development","kazy",pathlib.Path(root))
        for name in ("verify","baseline","dc","run","backup","start","restore","expected_ids","backup_identity"):
            setattr(a,name,MagicMock())
        a.baseline.return_value={"api":"local-api","web":"local-web","commit":"old"}
        a.verified_candidate=sync.validate_release(release(),"development")
        a.backup.return_value={"file":"verified.dump","sha256":"abc","bytes":42}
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


    def test_legacy_baseline_preserves_all_three_and_managed_drift_fails(self):
        with tempfile.TemporaryDirectory() as root:
            a=sync.Agent("development","kazy",pathlib.Path(root))
            ids={name:"sha256:"+char*64 for name,char in zip(sync.SERVICES,"abc")}
            a.running_ids=MagicMock(return_value=ids)
            tags={}
            def docker(*args,**kwargs):
                if args[1:3]==("image","tag"):
                    tags[args[4]]=args[3]
                elif args[1:3]==("image","inspect"):
                    return tags[args[-1]]
                else:
                    raise AssertionError(args)
            a.run=MagicMock(side_effect=docker)
            old=a.baseline()
            self.assertNotEqual(old["api"],old["worker"])
            self.assertEqual(old["image_ids"],ids)
            self.assertEqual(a.expected_ids(old),ids)
            a.state["current"]=old
            a.running_ids.return_value=dict(ids,worker=ids["api"])
            with self.assertRaisesRegex(RuntimeError,"differ"):
                a.baseline()
            tags[old["worker"]]=ids["api"]
            with self.assertRaisesRegex(RuntimeError,"changed"):
                a.expected_ids(old)

    def test_release_always_uses_api_for_worker(self):
        with tempfile.TemporaryDirectory() as root:
            a=sync.Agent("development","kazy",pathlib.Path(root))
            a.run=MagicMock(side_effect=["sha256:"+"d"*64,"sha256:"+"e"*64])
            ids=a.expected_ids(sync.validate_release(release(),"development"))
            self.assertEqual(ids["api"],ids["worker"])
            self.assertNotEqual(ids["api"],ids["web"])

    def test_invalid_backup_blocks_restore_before_database_commands(self):
        with tempfile.TemporaryDirectory() as root:
            a=sync.Agent("development","kazy",pathlib.Path(root))
            path=a.directory/"backup.dump"
            path.write_bytes(b"tampered")
            a.db=MagicMock()
            with self.assertRaisesRegex(RuntimeError,"checksum"):
                a.restore({"backup":{"file":path.name,"bytes":8,"sha256":"0"*64},"token":"a"*16})
            a.db.assert_not_called()


    def test_zip_baseline_without_worker_is_explicit_and_exact(self):
        with tempfile.TemporaryDirectory() as root:
            a=sync.Agent("development","kazy-ci-zip",pathlib.Path(root),adopt_legacy=True)
            ids={"api":"sha256:"+"a"*64,"web":"sha256:"+"b"*64}
            self.assertEqual(a.topology({"image_ids":ids}),("web","api"))
            a.running_ids=MagicMock(return_value=ids)
            a.dc=MagicMock(return_value="")
            tags={}
            def docker(*args,**kwargs):
                if args[1:3]==("image","tag"):
                    tags[args[4]]=args[3]
                elif args[1:3]==("image","inspect"):
                    return tags[args[-1]]
                else:
                    raise AssertionError(args)
            a.run=MagicMock(side_effect=docker)
            old=a.baseline()
            self.assertNotIn("worker",old)
            self.assertEqual(a.expected_ids(old),ids)
            self.assertEqual(a.topology(old),("web","api"))
            self.assertEqual(a.current_topology(),("web","api"))

    def test_legacy_rollback_removes_only_introduced_worker(self):
        with tempfile.TemporaryDirectory() as root:
            a=self.agent(root)
            old={"api":"local-api","web":"local-web","commit":"old",
                 "image_ids":{"api":"sha256:"+"a"*64,"web":"sha256:"+"b"*64}}
            a.state["pending"]={"old":old,"candidate":{"commit":"bad"},"backup":a.backup.return_value,"token":"a"*16}
            a.dc.return_value="existing-fixture-container"
            a.rollback()
            self.assertIn(call("rm","-f","worker"),a.dc.call_args_list)
            self.assertEqual(a.state["current"],old)
            a.start.assert_called_once_with(old)
            self.assertNotIn(call("rm","-f","db"),a.dc.call_args_list)

    def test_legacy_mode_rejected_in_staging(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError,"only supported"):
                sync.Agent("staging","kazy-staging",pathlib.Path(root),adopt_legacy=True)
            with self.assertRaisesRegex(ValueError,"own .env"):
                sync.Agent("staging","kazy-staging",pathlib.Path(root),env_file="original.env")

    def test_preview_manifest_not_accepted_by_development(self):
        data=dict(release(),channel="preview-pr11")
        with self.assertRaisesRegex(ValueError,"channel"):
            sync.validate_release(data,"development")
        self.assertEqual(sync.validate_release(data,"preview-pr11")["commit"],data["commit"])
