import json
from pathlib import Path
import plistlib
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import closing

from deployment import portable as p
from deployment import history_schema
from deployment.snapshot import CONFIG, REMOTE


class Transport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root/"fictional"
        self.archive = self.root/"encrypted.gpg"
        self.output = self.root/"new"
        self.secret = "fictional rehearsal only"
        self.put(p.BINARY).chmod(0o700)
        self.put(p.APP/"Contents/Info.plist")
        self.put(p.PLIST, plistlib.dumps({"defaultChatMode":"quality","unrelated":"omit"}))
        for file in ("VERSION", "remote_service.py", "release.pub", "verify-browser"):
            self.put(REMOTE/"app"/file)
        self.put(REMOTE/"Recovery/web_release.py")
        self.put(REMOTE/"Recovery/scripts/updater.py")
        self.put(REMOTE/"previous-ab/app/VERSION", b"v0.7.3")
        self.put(REMOTE/"previous-ab/app/remote_service.py")
        previous = dict(version="v0.7.3", slot="previous-ab",
                        digest=p.slot_digest(self.home/REMOTE/"previous-ab/app"))
        self.put(REMOTE/"release-state", json.dumps({"previous":previous}).encode())
        self.put(REMOTE/"trust.json", b'{"browser":{"key":"old-device","access":["notes"]},"invite":{"digest":"omit"}}')
        self.put(REMOTE/"Documents/sample.txt")
        self.put(REMOTE/"Notes/demo.md")
        self.put(CONFIG/"models.json", b'{}')
        self.put(CONFIG/"settings/logo.png")
        for scope in ("personal", "work"):
            self.put(CONFIG/f"memory-{scope}.json", b'{"revision":0,"items":{}}')
            self.put(CONFIG/f"settings/{scope}.json", b'{}')

    def put(self, item, data=b"fictional"):
        path = self.home/item
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o600)
        return path

    def test_closed_on_invalid_sources(self):
        for name in ("jobs/current", "interrupted-job", "Documents/secret.txt"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as work:
                bad = self.put(REMOTE/name, b"-----BEGIN OPENSSH PRIVATE KEY-----")
                with self.assertRaises(ValueError):
                    p.pack(self.home, Path(work))
                bad.unlink()
        (self.home/REMOTE/"previous-ab/app/VERSION").unlink()
        with self.assertRaises(ValueError):
            p.pack(self.home, self.root)

    def test_legacy_slot_and_ambiguous_rollback(self):
        (self.home/REMOTE/"release-state").unlink()
        p.pack(self.home, self.root)
        account = p.unpack(self.root)/"account"
        self.assertTrue((account/REMOTE/"previous-ab/app/VERSION").is_file())
        self.put(REMOTE/"previous-cd/app/VERSION")
        with self.assertRaises(ValueError):
            p.legacy_slot(self.home)

    def test_inventory_and_wal(self):
        for scope in ("personal", "work"):
            path = self.put(REMOTE/f"Conversations/{scope}.sqlite", b"")
            path.parent.chmod(0o700)
            db = sqlite3.connect(path)
            self.addCleanup(db.close)
            for statement in history_schema.SCHEMAS[1]:
                db.execute(statement)
            db.execute("PRAGMA user_version=1")
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("insert into chats(id,source) values('example','documents')")
            db.commit()
            db.execute("delete from chats")
        for name in (".ssh/release", ".config/gh/hosts.yml", ".ollama/models/model",
                     REMOTE/"app/.git/config", REMOTE/"app/__pycache__/old.pyc",
                     REMOTE/"app/signing.key", REMOTE/"secondary.json"):
            self.put(name, b"never include")
        p.pack(self.home, self.root)
        restored = p.unpack(self.root)
        account = restored/"account"
        self.assertFalse((account/REMOTE/"trust.json").exists())
        self.assertTrue((account/p.BINARY).stat().st_mode & 0o100)
        for item in (CONFIG/"models.json", CONFIG/"settings/logo.png", REMOTE/"Notes/demo.md",
                     REMOTE/"Documents/sample.txt", REMOTE/"previous-ab/app/VERSION"):
            self.assertTrue((account/item).is_file())
        for scope in ("personal", "work"):
            with closing(sqlite3.connect(account/REMOTE/f"Conversations/{scope}.sqlite")) as db:
                self.assertEqual(db.execute("SELECT source FROM chats").fetchall(), [("documents",)])
        record = json.loads((restored/p.REVIEW).read_text())
        self.assertTrue(record["inactive"])
        self.assertEqual(record["devices"][0]["access"], ["notes"])
        self.assertEqual(record["preferences"], {"defaultChatMode":"quality"})
        for secret in (b"old-device", b"never include", b'"omit"'):
            self.assertNotIn(secret, (self.root/"data.zip").read_bytes())

    def test_unexpected_archive_member_and_modified_slot(self):
        p.pack(self.home, self.root)
        with zipfile.ZipFile(self.root/"data.zip", "a") as archive:
            archive.writestr("../unexpected", "forbidden")
        with self.assertRaises(ValueError):
            p.unpack(self.root)
        self.assertFalse((self.root/"unexpected").exists())
        self.put(REMOTE/"previous-ab/app/remote_service.py", b"changed")
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            p.pack(self.home, Path(tmp))

    @unittest.skipUnless(shutil.which("gpg"), "requires GnuPG")
    def test_encrypted_transfer_and_wrong_password(self):
        receipt = p.export(self.home, self.archive, self.secret)
        copy = self.root/"independent.gpg"
        shutil.copyfile(self.archive, copy)
        self.assertNotIn(b"fictional", copy.read_bytes())
        with self.assertRaises(subprocess.CalledProcessError):
            p.inspect(copy, receipt, self.secret+"wrong", self.output)
        self.assertFalse(self.output.exists())
        p.inspect(copy, receipt, self.secret)
        p.inspect(copy, receipt, self.secret, self.output)
        self.assertTrue((self.output/"account"/p.BINARY).is_file())
        with self.assertRaises(ValueError):
            p.inspect(copy, receipt, self.secret, self.output)
        copy.write_bytes(copy.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            p.inspect(copy, receipt, self.secret)


if __name__ == "__main__":
    # Cross-Mac drill. This entry point can export only its own fictional fixture.
    import sys
    if len(sys.argv) != 3 or sys.argv[1] != "--demo":
        sys.exit("Use --demo NEW-FILE.gpg for fictional data only")
    case = Transport()
    case.setUp()
    try:
        print("Fictional receipt SHA-256", p.export(case.home, Path(sys.argv[2]).absolute(), case.secret))
    finally:
        case.doCleanups()
