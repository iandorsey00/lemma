import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import conversation
from remote_settings import manage
from trusted import Registry, Rejected, Trusted


class RemoteSettingsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.source = self.home / "Library"
        self.source.mkdir()
        self.root = self.home / "Remote"
        self.root.mkdir(mode=0o700)
        self.db = Registry(self.root)
        self.db.enroll(self.db.invite(), "demo")
        self.state = manage(self.db, {"action": "status"})

    def change(self, action, **fields):
        self.state = manage(self.db, dict(action=action, generation=self.state["generation"],
                                          revision=self.state["revision"], **fields))

    def test_individual_grants_and_stale_sheet(self):
        self.assertEqual(self.state["access"], [])
        stale = self.state
        self.change("access", access=["profile", "notes"])
        self.change("access", access=["notes"])
        self.assertEqual(self.state["access"], ["notes"])
        with self.assertRaises(ValueError):
            self.change("access", access=["work"])
        with self.assertRaises(ValueError):
            manage(self.db, dict(action="access", generation=stale["generation"],
                                 revision=stale["revision"], access=["documents"]))
        self.db.revoke()
        self.db.enroll(self.db.invite(), "new")
        with self.assertRaises(ValueError):
            self.change("access", access=["profile"])
        self.db.revoke()
        self.assertFalse(manage(self.db, {"action": "status"})["paired"])

    @patch("trusted.verify")
    @patch("local_intelligence.chat", return_value="Sample [1]")
    def test_approved_snapshot_and_localized_retrieval(self, chat, verify):
        worker = Trusted("demo", "https://example.invalid", "Demo", None, self.db)
        def ask():
            return worker.signed("/context", json.dumps({"mode": "documents", "text": "计划.md"}).encode(),
                                 "demo", "sig", worker.challenge()["nonce"])
        original = self.source / "计划.md"
        original.write_text("Autumn 秋天")
        original.chmod(0o644)
        (self.source / "nested").mkdir()
        (self.source / "nested/other.md").write_text("unrelated")
        (self.source / "link.txt").symlink_to(original)
        (self.source / "data.csv").write_text("excluded")
        self.change("add", mode="documents", folder=True, path=str(self.source))
        snapshot = self.root / "Documents" / original.name
        self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.state["libraries"], {"documents": [original.name], "notes": []})
        original.write_text("Winter")
        with self.assertRaises(Rejected):
            ask()
        self.change("access", access=["documents"])
        settings = self.home / "settings"
        settings.mkdir(mode=0o700)
        config = settings / "personal.json"
        config.touch(mode=0o600)
        with patch.object(conversation, "PROFILE", self.home / "profile"):
            for language, marker in [("en", "Reply in English"), ("zh-Hans", "简体中文")]:
                config.write_text(json.dumps({"language": language}))
                self.assertEqual(ask()["sources"], ["[1] 计划.md · line 1"])
                system, payload = chat.call_args.args
                self.assertIn(marker, system)
                self.assertEqual(payload["evidence"][0]["text"], "Autumn 秋天")
            self.change("remove", mode="documents", name=original.name)
            self.assertEqual(ask()["answer"], "没有找到相关段落。试试输入文件名或文档中的一句话。")
        self.assertEqual(original.read_text(), "Winter")
        self.assertEqual(next(self.root.glob("removed-*/计划.md")).read_text(), "Autumn 秋天")

    def test_empty_or_unsafe_library_does_not_prevent_revocation(self):
        from chat_contract import library
        self.change("access", access=["notes"])
        self.assertEqual(library(self.root, "notes").passages, [])
        (self.root / "Notes").symlink_to(self.source)
        self.change("access", access=[])
        self.assertEqual(self.state["access"], [])
        self.assertNotIn("notes", self.state["libraries"])

    def test_single_file_and_batch_failure(self):
        path = self.source / "sample.md"
        path.write_text("One")
        self.change("add", mode="notes", folder=False, path=str(path))
        self.assertEqual(self.state["access"], [])
        (self.source / "other.txt").write_text("Two")
        with self.assertRaises(ValueError):
            self.change("add", mode="notes", folder=True, path=str(self.source))
        self.assertFalse((self.root / "Notes/other.txt").exists())
        with self.assertRaises(ValueError):
            self.change("remove", mode="notes", name="../trust.json")
        for payload in [b"\x00", b"\xff", b"x" * (8 * 1024 * 1024 + 1)]:
            path.write_bytes(payload)
            with self.assertRaises(ValueError):
                self.change("add", mode="documents", folder=False, path=str(path))
        self.assertFalse((self.root / "Documents").exists())
