import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from deployment import history_schema
from deployment.snapshot import snapshot, REMOTE, CONFIG, SIGNER


class OfflineRecovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root/"home"
        self.backup = self.root/"backup"
        self.staged = self.root/"staged"
        for path in [REMOTE/"app/VERSION", REMOTE/"Recovery/web_release.py", REMOTE/"Documents/example",
                     CONFIG/"memory-personal.json", CONFIG/"settings/logo.png", REMOTE/"trust.json",
                     SIGNER/"history.json", SIGNER/"release", SIGNER/"app.pem"]:
            f = self.home/path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("fixture")
        legacy = self.home/CONFIG/"memory-personal.json"
        legacy.chmod(0o600)
        legacy.write_text(json.dumps(dict(revision=0,items={})))
        (self.home/SIGNER/"authority.json").write_text(json.dumps(dict.fromkeys(
            "origin login appId installationId signingKey appKey pin".split(), "fixture")))

    def test_separate_archives_and_suspended_restore(self):
        for scope in ("account", "signer"):
            copy = self.root/scope
            target = self.root/(scope+"-restore")
            snapshot("backup", scope, self.home, copy)
            snapshot("restore", scope, copy, target)
            self.assertFalse((target/SIGNER/"release").exists())
            self.assertFalse((target/SIGNER/"app.pem").exists())
            self.assertFalse((target/REMOTE/"trust.json").exists())
            self.assertEqual((target/SIGNER/"SUSPENDED").exists(), scope == "signer")
            self.assertEqual((target/SIGNER/"history.json").exists(), scope == "signer")
            for item in (CONFIG/"memory-personal.json", REMOTE/"Documents/example",
                         REMOTE/"Recovery/web_release.py", REMOTE/"app/VERSION"):
                self.assertEqual((target/item).exists(), scope == "account")
            with self.assertRaises(ValueError):
                snapshot("restore", scope, copy, target)

    def test_reject_links_key_material_and_corruption(self):
        f = self.home/REMOTE/"Documents/extra"
        f.symlink_to(self.home/SIGNER/"release")
        with self.assertRaises(ValueError):
            snapshot("backup", "account", self.home, self.root/"linked")
        f.unlink()
        f.write_text("-----BEGIN OPENSSH PRIVATE KEY-----")
        with self.assertRaises(ValueError):
            snapshot("backup", "account", self.home, self.root/"secret")
        f.unlink()
        snapshot("backup", "account", self.home, self.backup)
        (self.backup/REMOTE/"app/VERSION").write_text("changed")
        with self.assertRaises(ValueError):
            snapshot("restore", "account", self.backup, self.staged)
        self.assertFalse((self.staged/"verified").exists())

    def test_wizard_guards(self):
        subprocess.run(["sh", "-n", "setup-release-authority.sh"], check=True)
        for option in ("--install", "--enroll", "--practice", "--start", "--suspend", "--uninstall"):
            result = subprocess.run(["sh", "setup-release-authority.sh", option], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def history(self, scope, version=2):
        import sqlite3
        folder = self.home/REMOTE/"Conversations"
        folder.mkdir(mode=0o700, exist_ok=True)
        path = folder/(scope+".sqlite")
        path.touch(mode=0o600)
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        for level in range(1, version+1):
            for statement in history_schema.SCHEMAS[level]:
                db.execute(statement)
            db.execute(f"PRAGMA user_version={level}")
        db.execute("INSERT INTO chats(id,title) VALUES(1,?)", (scope,))
        db.commit()
        return db

    def test_wal_snapshot_both_scopes_and_incomplete_transaction(self):
        from contextlib import closing
        import sqlite3
        for scope in ("personal", "work"):
            db = self.history(scope)
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("INSERT INTO turns(chat,answer) VALUES(1,?)", (scope+" 旅行",))
            db.commit()
            db.execute("INSERT INTO turns(chat,answer) VALUES(1,'pending')")
        history = REMOTE/"Conversations"
        (self.home/history/"personal.before-1-copy.sqlite").write_bytes(b"excluded")
        snapshot("backup", "account", self.home, self.backup)
        snapshot("restore", "account", self.backup, self.staged)
        for folder in (self.backup/history, self.staged/history):
            self.assertEqual(sorted(f.name for f in folder.iterdir()), ["personal.sqlite", "work.sqlite"])
            for path in folder.iterdir():
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute("SELECT answer FROM turns").fetchall(), [(path.stem+" 旅行",)])

    def test_interrupted_backup_and_restore_retry(self):
        from unittest.mock import patch
        self.history("personal")
        self.history("work")
        for operation, src, out in [("backup", self.home, self.backup),
                                    ("restore", self.backup, self.staged)]:
            with patch("deployment.snapshot.checked_history", side_effect=[2, KeyboardInterrupt()]):
                with self.assertRaises(KeyboardInterrupt):
                    snapshot(operation, "account", src, out)
            self.assertFalse(out.exists())
            snapshot(operation, "account", src, out)
            self.assertTrue((out/"verified").is_file())

    def test_invalid_history_fails_closed(self):
        db = self.history("personal")
        for statement in ("PRAGMA user_version=99", "PRAGMA user_version=2; INSERT INTO turns(chat) VALUES(3)"):
            db.executescript(statement)
            with self.assertRaises(ValueError):
                snapshot("backup", "account", self.home, self.backup)
            self.assertFalse(self.backup.exists())
        db.execute("DELETE FROM turns")
        db.commit()
        snapshot("backup", "account", self.home, self.backup)
        path = self.backup/REMOTE/"Conversations/personal.sqlite"
        path.write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            snapshot("restore", "account", self.backup, self.staged)
        self.assertFalse(self.staged.exists())

    def test_history_links_and_secret_exclusion(self):
        db = self.history("personal")
        db.execute("INSERT INTO turns(chat,answer) VALUES(1,'-----BEGIN OPENSSH PRIVATE KEY-----')")
        db.commit()
        with self.assertRaises(ValueError):
            snapshot("backup", "account", self.home, self.backup)
        db.close()
        path = self.home/REMOTE/"Conversations/personal.sqlite"
        path.unlink()
        path.symlink_to(self.home/SIGNER/"release")
        with self.assertRaises(ValueError):
            snapshot("backup", "account", self.home, self.backup)

    def test_process_loss_before_publish_and_legacy_archive(self):
        import sys
        # Exit after the verified staging marker, before atomic publication.
        result = subprocess.run([sys.executable, "-B", "-c", """
from deployment import snapshot
import os, sys
from pathlib import Path
original = snapshot.write_copy
def crash(*args):
    original(*args)
    os._exit(77)
snapshot.write_copy = crash
snapshot.snapshot("backup", "account", Path(sys.argv[1]), Path(sys.argv[2]))
""", self.home, self.backup])
        self.assertEqual(result.returncode, 77)
        self.assertFalse(self.backup.exists())
        abandoned, = self.root.glob(".incomplete-*/copy")
        with self.assertRaises(ValueError):
            snapshot("restore", "account", abandoned, self.staged)
        snapshot("backup", "account", self.home, self.backup)
        index = self.backup/"inventory"
        legacy = json.loads(index.read_bytes())
        self.assertEqual(legacy.pop("history"), {})
        legacy["format"] = 1
        index.write_text(json.dumps(legacy))
        snapshot("restore", "account", self.backup, self.staged)
        self.assertFalse((self.staged/REMOTE/"Conversations").exists())

    def test_schema_contract_and_source_immutability(self):
        db = self.history("personal")
        original = self.home/REMOTE/"Conversations/personal.sqlite"
        for damage in (
            "PRAGMA user_version=1",
            "ALTER TABLE turns DROP COLUMN refs",
            "DROP INDEX active",
            "DROP INDEX active; CREATE INDEX active ON turns(status)",
            "DROP INDEX timeline; CREATE INDEX timeline ON turns(seq,chat)",
            "DROP INDEX recent",
            "ALTER TABLE chats ADD COLUMN preference TEXT",
            "ALTER TABLE requests ADD COLUMN unexpected INTEGER",
            "DROP TABLE requests; CREATE TABLE requests(id TEXT, digest TEXT, target TEXT)",
            "DROP TABLE turns; CREATE TABLE turns AS SELECT 1 AS seq",
            "DROP INDEX active; PRAGMA user_version=1",
        ):
            with self.subTest(damage=damage):
                db.executescript("BEGIN;"+damage+";COMMIT;")
                before = original.read_bytes()
                with self.assertRaises(ValueError):
                    snapshot("backup", "account", self.home, self.backup)
                self.assertFalse(self.backup.exists())
                self.assertEqual(original.read_bytes(), before)
                db.close()
                original.unlink()
                db = self.history("personal")

    def test_genuine_versions_and_interrupted_migration_probe(self):
        import sqlite3
        from unittest.mock import patch
        from contextlib import closing
        self.history("personal", 1)
        self.history("work", 2)
        path = REMOTE/"Conversations/personal.sqlite"
        before = (self.home/path).read_bytes()
        migrate = history_schema.migrate
        def interrupt(probe, db):
            if probe is None:
                return migrate(probe, db)
            self.assertNotEqual(probe, self.home/path)
            db.execute("BEGIN IMMEDIATE")
            db.execute(history_schema.SCHEMAS[2][0])
            raise KeyboardInterrupt
        with patch.object(history_schema, "migrate", side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                snapshot("backup", "account", self.home, self.backup)
        self.assertFalse(self.backup.exists())
        self.assertEqual(before, (self.home/path).read_bytes())
        snapshot("backup", "account", self.home, self.backup)
        saved = (self.backup/path).read_bytes()
        with patch.object(history_schema, "migrate", side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                snapshot("restore", "account", self.backup, self.staged)
        self.assertFalse(self.staged.exists())
        self.assertEqual(saved, (self.backup/path).read_bytes())
        snapshot("restore", "account", self.backup, self.staged)
        self.assertEqual(saved, (self.staged/path).read_bytes())
        with closing(sqlite3.connect(self.staged/path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            migrate(self.staged/path, db)
            self.assertEqual(db.execute("SELECT title,preference FROM chats").fetchone(), ("personal", "quality"))

    def test_restore_mislabeled_archive_even_with_matching_inventory(self):
        import hashlib
        import sqlite3
        from contextlib import closing
        self.history("personal")
        snapshot("backup", "account", self.home, self.backup)
        snapshot("restore", "account", self.backup, self.staged)
        path = REMOTE/"Conversations/personal.sqlite"
        before = (self.staged/path).read_bytes()
        bad = self.backup/path
        with closing(sqlite3.connect(bad)) as db:
            db.execute("PRAGMA user_version=1")
        index = self.backup/"inventory"
        inventory = json.loads(index.read_bytes())
        inventory["files"][str(path)][0] = hashlib.sha256(bad.read_bytes()).hexdigest()
        inventory["history"]["personal.sqlite"] = 1
        index.write_text(json.dumps(inventory))
        for target in (self.staged, self.root/"invalid"):
            with self.assertRaises(ValueError):
                snapshot("restore", "account", self.backup, target)
        self.assertFalse((self.root/"invalid").exists())
        self.assertEqual(before, (self.staged/path).read_bytes())

    def test_memory_validation_before_verification(self):
        import hashlib
        path = CONFIG/"memory-personal.json"
        source = self.home/path
        snapshot("backup","account",self.home,self.backup)
        good = source.read_bytes()
        for malformed in ('{}','{"revision":0,"items":{},"schema":3}', '{"revision":0,"items":{},"schema":2}'):
            source.write_text(malformed)
            with self.assertRaises(ValueError):
                snapshot("backup","account",self.home,self.staged)
            self.assertFalse(self.staged.exists())
            self.assertEqual((self.backup/path).read_bytes(),good)
        (self.backup/path).write_bytes(source.read_bytes())
        index = self.backup/"inventory"
        data = json.loads(index.read_bytes())
        data["files"][str(path)][0] = hashlib.sha256(source.read_bytes()).hexdigest()
        index.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            snapshot("restore","account",self.backup,self.staged)
        self.assertFalse(self.staged.exists())

    def test_capacity_and_restricted_inference_on_old_and_new_archives(self):
        import hashlib
        path = CONFIG/"memory-personal.json"
        source = self.home/path
        data = dict(revision=500,items={},scope="personal",schema=2,meta={},policy="explicit",
                    since=1,muted=[],dismissed=[])
        for i in range(500):
            key = str(i+1)
            data["items"][key] = dict(text=f"{i:03}"+"茶"*42+"x"*(2+(i<36)), source="confirmed", docs=False)
            data["meta"][key] = dict(category="knowledge" if i else "inference",origin="edited",
                state="active",chat="",turn="",pinned=False,created=1,updated=1,expires="",review="",replaces="")
        raw = json.dumps(data,ensure_ascii=False,indent=2)
        source.write_text(raw)
        snapshot("backup","account",self.home,self.backup)
        self.assertEqual(source.read_text(),raw)
        def check(root):
            items = json.loads((root/path).read_text())["items"]
            self.assertEqual(len(items),500)
            self.assertEqual(items["1"]["source"],"inferred")
            self.assertEqual(items["2"]["source"],"confirmed")
        check(self.backup)
        snapshot("restore","account",self.backup,self.staged)
        check(self.staged)
        # Historical digest must still be enforced even if the repair yields the same output.
        (self.backup/path).write_text(raw)
        dest = self.root/"older"
        with self.assertRaises(ValueError):
            snapshot("restore","account",self.backup,dest)
        self.assertFalse(dest.exists())
        index = self.backup/"inventory"
        inventory = json.loads(index.read_bytes())
        inventory["files"][str(path)][0] = hashlib.sha256(raw.encode()).hexdigest()
        index.write_text(json.dumps(inventory))
        snapshot("restore","account",self.backup,dest)
        check(dest)
        self.assertEqual((self.backup/path).read_text(),raw)
        data["items"]["1"]["text"] += "x"
        source.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            snapshot("backup","account",self.home,self.root/"invalid")
        self.assertFalse((self.root/"invalid").exists())
        check(self.staged)
