import concurrent.futures
import json
from pathlib import Path
import secrets
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import conversation
import history
import local_intelligence as model
from remote_chat import Rejected
from remote_settings import manage
from trusted import Registry, Trusted


def token():
    return secrets.token_hex(16)


class Saved(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.store = history.Store(self.root, "personal")
        self.db = Registry(self.root)
        self.db.enroll(self.db.invite(), "device")
        self.gen = self.db.check("device")
        self.worker = Trusted("test", "https://fixture.invalid", "Demo", None, self.db)
        for mock in (patch("trusted.verify"), patch.object(conversation, "PROFILE", self.root/"profile"),
                     patch.object(model, "chat", return_value="第二天 · Garden")):
            self.chat = mock.start()
            self.addCleanup(mock.stop)

    def allow(self, *rights):
        status = manage(self.db, dict(action="status"))
        manage(self.db, dict(action="history", generation=self.gen, revision=status["revision"],
                             history=list(rights)))

    def phone(self, path="/history", **body):
        return self.worker.signed(path, json.dumps(body).encode(), "device", "signature",
                                  self.worker.challenge()["nonce"])

    def new(self, source=""):
        return self.store.request(dict(op="create", token=token(), source=source))["id"]

    def read(self, cid):
        return self.store.request(dict(op="read", id=cid))

    def send(self, cid, question="Plan 旅行"):
        body = dict(op="send", text=question, token=token(), id=cid, rev=self.read(cid)["rev"])
        self.store.request(body)
        return body

    def finish(self, cid):
        for _ in range(100):
            r = self.read(cid)
            if r["turns"][-1]["status"] != "generating":
                return r
            time.sleep(.02)
        self.fail("Turn did not settle")

    def test_shared_multi_turn(self):
        cid = self.new()
        self.send(cid)
        with self.assertRaises(Rejected):
            self.phone(op="list")
        self.allow("read")
        row = self.phone(op="list")["items"][0]
        with self.assertRaises(Rejected):
            self.phone(op="send", id=cid, rev=row["rev"], token=token(), text="next")
        self.allow("read", "write")
        body = dict(op="send", id=cid, rev=row["rev"], token=token(), text="Make day two easier")
        self.phone(**body)
        self.phone(**body)
        state = self.finish(cid)
        self.assertEqual(len(state["turns"]), 2)
        self.assertEqual(self.chat.call_args.args[1]["history"], [["Plan 旅行", "第二天 · Garden"]])
        self.assertEqual(self.chat.call_count, 2)
        self.assertNotIn("turns", self.phone(op="read", id=cid, known=state["rev"]))
        self.assertEqual(self.phone(op="read", id=cid, after=state["turns"][1]["seq"])["turns"],
                         state["turns"][1:])
        with self.assertRaises(ValueError):
            self.phone(**dict(body, token=token()))
        self.db.revoke()
        with self.assertRaises(Rejected):
            self.phone(op="read", id=cid)

    def test_search_lifecycle(self):
        cid = self.new()
        self.store.request(dict(op="rename", id=cid, rev=1, title="我的 Plan"))
        old = self.send(cid)
        row = self.read(cid)
        self.assertEqual(row["title"], "我的 Plan")
        for q in ("二天", "的 pLaN", "旅行", "ＧＡＲＤＥＮ"):
            self.assertEqual(self.store.request(dict(op="list", query=q))["items"][0]["id"], cid)
        for op in ("pin", "archive"):
            row = self.store.request(dict(op=op, id=cid, rev=row["rev"]))
        self.assertEqual(self.store.request(dict(op="list"))["items"], [])
        self.assertEqual(self.store.request(dict(op="list", archived=True))["items"][0]["pinned"], 1)
        self.assertIn("Garden", self.store.request(dict(op="export", id=cid, rev=row["rev"]))["text"])
        self.store.request(dict(op="delete", id=cid, rev=row["rev"], confirm=cid))
        with self.assertRaises(PermissionError):
            self.store.request(old)
        for table in ("chats", "turns"):
            with self.store.connect() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone()[0], 0)

    def test_citation_revocation_and_replacement(self):
        docs = self.root/"Documents"
        docs.mkdir(mode=0o700)
        source = docs/"guide.md"
        source.touch(mode=0o600)
        source.write_text("Fictional blue river")
        cid = self.new("documents")
        self.send(cid, "guide.md")
        self.send(cid, "Explain again")
        self.allow(*history.RIGHTS)
        self.assertFalse(self.phone(op="list", query="guide")["items"])
        self.db.set_access(self.gen, ["documents"])
        row = self.phone(op="read", id=cid)
        self.assertIn("guide.md", str(row["turns"][0]["refs"]))
        self.assertNotIn("blue river", str(row))
        self.db.set_access(self.gen, [])
        for op in ("read", "export", "delete", "send", "clear"):
            with self.assertRaises(Rejected):
                self.phone(op=op, id=cid, rev=row["rev"], token=token(), confirm="personal")
        self.db.set_access(self.gen, ["documents"])
        source.write_text("New file")
        self.assertFalse(self.phone(op="list", query="Garden")["items"])
        self.assertTrue(self.read(cid)["unavailable"])
        with self.assertRaises(ValueError):
            self.send(cid)
        source.unlink()
        with self.assertRaises(Rejected):
            self.phone(op="read", id=cid)

    def test_account_scope_and_permissions(self):
        cid = self.new()
        for other in (history.Store(self.root/"other", "personal"), history.Store(self.root, "work")):
            with self.assertRaises(PermissionError):
                other.request(dict(op="read", id=cid))
        self.assertEqual(self.store.path.stat().st_mode & 0o077, 0)
        self.allow("read", "delete")
        with self.assertRaises(ValueError):
            self.phone(op="list", scope="work")
        with self.assertRaises(ValueError):
            self.phone(op="clear", confirm="work")
        self.phone(op="clear", confirm="personal")
        self.assertFalse(self.phone(op="list")["items"])

    def test_migration_backup_rollback_and_interruption(self):
        with patch.object(history, "SCHEMA", 1):
            cid = self.new()
        with self.assertRaises(RuntimeError):
            with self.store.connect(True) as db:
                db.execute("DELETE FROM chats")
                raise RuntimeError
        self.assertEqual(self.read(cid)["id"], cid)
        backup, = self.store.folder.glob("*.before-*.sqlite")
        copy = history.Store(self.root/"restored", "personal")
        copy.path.touch(mode=0o600)
        copy.path.write_bytes(backup.read_bytes())
        self.assertEqual(copy.request(dict(op="read", id=cid))["id"], cid)
        with patch.object(history, "SCHEMA", 1), self.assertRaises(RuntimeError):
            self.read(cid)
        self.assertEqual(self.read(cid)["id"], cid)

    def test_concurrent_revision(self):
        cid = self.new()
        def edit(title):
            try:
                return self.store.request(dict(op="rename", id=cid, rev=1, title=title))
            except ValueError:
                return None
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results = list(pool.map(edit, ["Morning", "Night"]))
        self.assertEqual(sum(map(bool, results)), 1)

    def test_stop_delete_retry_and_orphan(self):
        cid = self.new()
        self.chat.side_effect = ValueError()
        self.send(cid)
        self.assertEqual(self.read(cid)["turns"][0]["status"], "failed")
        self.chat.side_effect = None
        self.store.request(dict(op="retry", id=cid, rev=self.read(cid)["rev"], token=token()))
        self.assertEqual(self.read(cid)["turns"][-1]["status"], "completed")
        with self.store.connect(True) as db:
            db.execute("UPDATE turns SET status='generating' WHERE seq=2")
        self.assertEqual(self.read(cid)["turns"][-1]["status"], "interrupted")
        for op in ("stop", "delete"):
            ready, done = threading.Event(), threading.Event()
            def delayed(*args):
                model.ACTIVE_STREAM.get().write("partial")
                ready.set()
                done.wait(5)
                return "late"
            self.chat.side_effect = delayed
            with concurrent.futures.ThreadPoolExecutor(1) as pool:
                future = pool.submit(self.send, cid)
                self.assertTrue(ready.wait(3))
                row = self.read(cid)
                self.store.request(dict(op=op, id=cid, confirm=cid, rev=row["rev"], turn=row["turns"][-1]["id"]))
                done.set()
                future.result()
            if op == "stop":
                self.assertEqual(self.read(cid)["turns"][-1]["status"], "stopped")
            else:
                with self.assertRaises(PermissionError):
                    self.read(cid)

    def test_temporary_stream_has_no_database(self):
        key = token()
        self.phone("/live", op="start", text="Hello", token=key)
        for _ in range(50):
            reply = self.phone("/live", op="poll", token=key)
            if reply["status"] == "completed":
                break
            time.sleep(.01)
        self.assertEqual(reply["answer"], "第二天 · Garden")
        self.assertFalse(self.store.path.exists())
        self.assertEqual(self.chat.call_args.args[1]["history"], [])

    def test_long_chat(self):
        cid = self.new()
        with self.store.connect(True) as db:
            db.executemany("""INSERT INTO turns(chat,id,question,answer,status,created)
                VALUES(?,?,?,?,'completed',1)""",
                           ((cid, token(), str(i), "春"*300) for i in range(2000)))
            pairs = history.recent(db, cid)
            self.assertEqual(pairs[-1][0], "1999")
            self.assertLess(len(pairs), 10)
        self.assertEqual(len(self.read(cid)["turns"]), history.PAGE)
        self.assertEqual(self.store.request(dict(op="list", query="1999"))["items"][0]["match"], 2000)

    def test_stream_hidden_reasoning(self):
        events = []
        result = model.Stream(events.append).read([
            b'{"message":{"content":"<thi"}}', b'{"message":{"content":"nk>hidden</thi"}}',
            b'{"message":{"content":"nk>Visible"},"done":true}'])
        self.assertEqual("".join(events), "Visible")
        self.assertEqual(result["message"]["content"], "Visible")
