import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

import conversation
import desktop
import identity
import memory
import web_release as releases
from trusted import Registry, Trusted, Rejected


class Instances(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        profile = patch.object(conversation, "PROFILE", self.root/"profile")
        profile.start()
        self.addCleanup(profile.stop)

    def test_language_and_isolation(self):
        folder = self.root/"settings"
        folder.mkdir(mode=0o700)
        config = folder/"personal.json"
        config.touch(mode=0o600)
        values = dict(language="zh-Hans", name="River", personality="concise", showMark=True)
        config.write_text(json.dumps(values))
        personal = conversation.assistant("personal")
        self.assertTrue(personal.showMark)
        token = identity.ACTIVE_IDENTITY.set(personal)
        try:
            for research in (True,False):
                self.assertIn("简体中文",conversation.prompt(research))
        finally:
            identity.ACTIVE_IDENTITY.reset(token)
        self.assertEqual(conversation.assistant("work"),identity.Identity())
        for bad in (dict(language="../"),dict(showMark=1),dict(plugin="file.py"),dict(port=443)):
            config.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                conversation.assistant("personal")

    def test_clear_only_reviewed_scope(self):
        session = desktop.Session()
        store = memory.Memory("personal")
        other = memory.Memory("work")
        store.run("/remember","Sample")
        other.run("/remember","Unrelated")
        msg = dict(action="deleteMemories",scope="personal",revision=1)
        with self.assertRaises(ValueError):
            session.handle(msg)
        store.run("/remember","Newer")
        msg["confirm"]="personal"
        with self.assertRaises(ValueError):
            session.handle(msg)
        self.assertEqual(len(store.load()["items"]),2)
        msg["revision"]=2
        with patch("desktop.emit"):
            session.handle(msg)
        self.assertEqual(store.load(),dict(items={},revision=3))
        self.assertEqual(len(other.load()["items"]),1)
        self.assertEqual(session.histories,{True:[],False:[]})

    def test_swap_and_rollback(self):
        app=self.root/"app"
        app.mkdir()
        (app/"VERSION").write_text("v1.0.0")
        (self.root/"trust.json").write_text("unchanged")
        candidate=self.root/"new"
        with self.assertRaises(FileNotFoundError):
            releases.swap(self.root,candidate,"v1.0.0",lambda:True)
        self.assertEqual(releases.installed(self.root),"v1.0.0")
        candidate.mkdir()
        (candidate/"VERSION").write_text("v1.0.1")
        with self.assertRaises(PermissionError):
            releases.swap(self.root,candidate,"v1.0.0",lambda:False)
        releases.swap(self.root,candidate,"v1.0.0",lambda:True)
        self.assertEqual(releases.installed(self.root),"v1.0.1")
        self.assertEqual((self.root/"trust.json").read_text(),"unchanged")

    @patch("web_release.stage")
    @patch("trusted.verify")
    def test_signed_confirmation(self,verify,stage):
        db=Registry(self.root)
        session=Trusted("test","https://example.invalid","River",Mock(),db)
        def send(route,body):
            return session.signed(route,json.dumps(body).encode(),"browser","sig",session.challenge()["nonce"])
        with self.assertRaises(Rejected):
            send("/updates",{})
        db.enroll(db.invite(),"browser")
        app=self.root/"app"
        app.mkdir()
        (app/"release.pub").touch()
        (app/"VERSION").write_text("v0.7.0")
        with patch.object(releases,"DATA",self.root), patch.object(releases.updater,"run",return_value=b"x refs/tags/v0.8.0"):
            offer=send("/updates",{})
            with self.assertRaises(ValueError):
                send("/install",dict(confirm="v0.9.0",token=offer["token"]))
            with patch("web_release.time.monotonic", return_value=1) as clock:
                stale = send("/updates", {})
                clock.return_value = 182
                with self.assertRaises(ValueError):
                    send("/install", dict(confirm=stale["latest"], token=stale["token"]))
            stage.assert_not_called()
            offer=send("/updates",{})
            req=dict(confirm=offer["latest"],token=offer["token"])
            self.assertEqual(send("/install",req),{"installed":"v0.8.0"})
            with self.assertRaises(ValueError):
                send("/install",req)
            self.assertTrue(stage.call_args.args[2]())
            db.revoke()
            with self.assertRaises(Rejected):
                stage.call_args.args[2]()
            stage.assert_called_once()

    def test_personal_logo(self):
        import base64
        folder=self.root/"settings"
        folder.mkdir(mode=0o700)
        config=folder/"personal.json"
        config.touch(mode=0o600)
        config.write_text('{"showMark":true}')
        icon=folder/"logo.png"
        icon.touch(mode=0o600)
        pixel=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
        icon.write_bytes(pixel)
        self.assertEqual(identity.personal_logo(self.root),pixel)
        db=Registry(self.root)
        worker=Trusted("test","https://example.invalid","Demo",Mock(),db)
        worker.logo=identity.personal_logo(self.root)
        self.assertNotIn("logo",worker.challenge())
        with patch("trusted.verify"):
            def resume():
                return worker.signed("/resume",b"{}","browser","signature",worker.challenge()["nonce"])
            with self.assertRaises(Rejected):
                resume()
            db.enroll(db.invite(),"browser")
            self.assertEqual(base64.b64decode(resume()["logo"]),pixel)
        icon.chmod(0o644)
        self.assertIsNone(identity.personal_logo(self.root))
        icon.chmod(0o600)
        config.write_text('{"showMark":false}')
        self.assertIsNone(identity.personal_logo(self.root))
        config.write_text('{"showMark":true}')
        icon.write_bytes(pixel[:16]+(1025).to_bytes(4,"big")+pixel[20:])
        self.assertIsNone(identity.personal_logo(self.root))
        icon.unlink()
        icon.symlink_to(config)
        self.assertIsNone(identity.personal_logo(self.root))
