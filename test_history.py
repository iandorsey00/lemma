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

        self.assertEqual(self.phone("/live", op="clear", token=key), {"cleared": True})
        with self.assertRaises(Rejected):
            self.phone("/live", op="poll", token=key)
        self.assertIsNone(self.worker.sessions[self.gen].job)
        self.assertFalse(self.store.path.exists())

    def test_temporary_stop_fences_late_completion_and_overlapping_requests(self):
        started, release, finished = threading.Event(), threading.Event(), threading.Event()
        def slow(*args):
            stream = model.ACTIVE_STREAM.get()
            stream.write("Partial")
            started.set()
            release.wait(5)
            try:
                stream.write("late")
            except InterruptedError:
                finished.set()
            return "late answer"
        self.chat.side_effect = slow
        first, second = token(), token()
        def start(key):
            return self.phone("/live", op="start", text="Example", token=key)
        self.addCleanup(release.set)
        start(first)
        self.assertTrue(started.wait(2))
        prior = self.worker.sessions[self.gen].job
        self.assertEqual(start(first)["answer"], "Partial")
        with self.assertRaises(Rejected):
            start(second)
        stopped = self.phone("/live", op="stop", token=first)
        self.assertEqual(stopped, dict(status="stopped", answer="", refs=[]))
        self.assertIsNone(self.worker.sessions[self.gen].job)
        self.assertEqual(prior["answer"], "")
        with self.assertRaises(Rejected):
            self.phone("/live", op="poll", token=first)
        with self.assertRaises(Rejected):
            start(first)
        # A clear before the replacement thread enters inference correctly
        # cancels it. Synchronize that entry before asserting two calls.
        replacement = threading.Event()
        def next_answer(*args):
            replacement.set()
            return "replacement"
        self.chat.side_effect = next_answer
        start(second)
        self.assertTrue(replacement.wait(2))
        release.set()
        self.assertTrue(finished.wait(2))
        self.phone("/live", op="clear", token=first)
        self.assertEqual(self.worker.sessions[self.gen].job["key"][-1], second)
        self.phone("/live", op="clear", token=second)
        self.assertEqual(self.chat.call_count, 2)
        self.assertFalse(self.store.path.exists())

    def test_stale_start_after_clear_and_forget(self):
        key = token()
        self.phone("/live", op="clear", token=key)
        with self.assertRaises(Rejected):
            self.phone("/live", op="start", text="Example", token=key)
        key = token()
        self.phone("/live", op="start", text="Example", token=key)
        job = self.worker.sessions[self.gen].job
        self.phone("/end")
        self.assertIsNone(self.worker.sessions[self.gen].job)
        self.assertTrue(job["disposed"].is_set())
        with self.assertRaises(Rejected):
            self.phone("/live", op="poll", token=key)

    def test_temporary_expiry_and_external_revocation_without_polls(self):
        with patch.object(history.Temporary, "CHECK", .02):
            for reason in ("disconnect", "external", "expired", "replacement"):
                self.db.revoke()
                self.db.enroll(self.db.invite(), "device")
                self.gen = self.db.check("device")
                key = token()
                self.phone("/live", op="start", text="Example", token=key)
                job = self.worker.sessions[self.gen].job
                for _ in range(100):
                    if job["status"] == "completed":
                        break
                    time.sleep(.01)
                self.assertEqual(job["status"], "completed")
                if reason == "disconnect":
                    job["deadline"] = time.monotonic()-1
                elif reason == "external":
                    Registry(self.root).revoke()
                elif reason == "replacement":
                    Registry(self.root).revoke()
                    self.db.enroll(self.db.invite(), "device")
                else:
                    with self.db.locked(True) as state:
                        state["browser"]["until"] = time.time()-1
                self.assertTrue(job["disposed"].wait(2), reason)
                with self.worker.sessions[self.gen].lock:
                    self.assertIsNone(self.worker.sessions[self.gen].job)
                    self.assertEqual(job["answer"], "")
                with self.assertRaises(Rejected):
                    self.phone("/live", op="poll", token=key)

    def test_disconnected_running_job_expires_and_cancels(self):
        started, cancelled = threading.Event(), threading.Event()
        def waiting(*args):
            stream = model.ACTIVE_STREAM.get()
            started.set()
            for _ in range(200):
                if stream.cancelled():
                    cancelled.set()
                    break
                time.sleep(.01)
            return "late"
        self.chat.side_effect = waiting
        with patch.object(history.Temporary, "CHECK", .02):
            self.phone("/live", op="start", text="Example", token=token())
            self.assertTrue(started.wait(2))
            job = self.worker.sessions[self.gen].job
            job["deadline"] = time.monotonic()-1
            self.assertTrue(cancelled.wait(2))
            self.assertIsNone(self.worker.sessions[self.gen].job)

    def test_revoked_sources_hide_all_history_surfaces(self):
        docs = self.root/"Documents"
        docs.mkdir(mode=0o700)
        file = docs/"garden.md"
        file.touch(mode=0o600)
        file.write_text("Garden plan")
        self.allow(*history.RIGHTS)
        for mode in ("documents", "memories", "inferred"):
            item = {"text": "Garden plan", "source": "inferred" if mode == "inferred" else "confirmed"}
            with self.subTest(mode=mode), patch("memory.Memory.load", return_value={"items": {"1": item}}):
                self.db.set_access(self.gen, [mode])
                cid = self.new(mode)
                self.send(cid, "garden.md" if mode == "documents" else "Garden")
                self.send(cid, "Continue")
                rev = self.read(cid)["rev"]
                self.phone(op="rename", id=cid, rev=rev, title="Private garden")
                row = self.phone(op="read", id=cid)
                self.assertEqual(row["turns"][-1]["status"], "completed")
                self.assertIn("Continue", self.phone(op="export", id=cid, rev=row["rev"])["text"])
                self.db.set_access(self.gen, [])
                for query in ("", "Private", "Continue", "第二天"):
                    self.assertEqual(self.phone(op="list", query=query)["items"], [])
                calls = self.chat.call_count
                for op in ("read", "summary", "export", "retry", "send", "rename", "pin"):
                    with self.assertRaises(Rejected):
                        self.phone(op=op, id=cid, rev=row["rev"], text="Continue", token=token())
                self.assertEqual(calls, self.chat.call_count)
                self.store.request(dict(op="clear", confirm="personal"))

    def test_real_native_pipe_and_web_package(self):
        import subprocess
        import sys
        import web_release
        import os
        from scripts.fixtures import web_release_071 as old
        # A separate interpreter is the desktop. Both processes see one scoped store.
        def call(request, script):
            response = subprocess.check_output([sys.executable, "-IB", script],
                input=json.dumps(dict(request, scope="personal")).encode(),
                env={"HOME": str(self.root), "PATH": os.environ["PATH"]})
            return json.loads(response)
        placeholder = self.root/"placeholder"
        placeholder.write_text("fixture")
        folder = self.root/"candidate"
        web_release.package(web_release.ROOT, folder, placeholder, placeholder)
        created = call(dict(op="create", token=token()), "history.py")
        cid = created["id"]
        self.assertEqual(call(dict(op="read", id=cid), folder/"history.py")["id"], cid)
        # A legacy code swap leaves the independent on-disk data untouched.
        remote = self.root/"Library/Application Support/Lemma/Remote"
        old.package(web_release.ROOT, remote/"app", placeholder, placeholder)
        before = (remote/"Conversations/personal.sqlite").read_bytes()
        (remote/"app/VERSION").write_text("v0.8.0")
        web_release.swap(remote, folder, "v0.8.0", lambda: True)
        web_release.swap(remote, next(remote.glob("previous-*/app")), web_release.release(web_release.ROOT), lambda: True)
        self.assertEqual((remote/"Conversations/personal.sqlite").read_bytes(), before)
        self.assertEqual(call(dict(op="read", id=cid), "history.py")["id"], cid)
        self.assertEqual(old.installed(remote), "v0.8.0")

    def test_interrupted_migration_is_atomic(self):
        import sqlite3
        with patch.object(history, "SCHEMA", 1):
            cid = self.new()
        with patch.dict(history.SCHEMAS, {2: [history.SCHEMAS[2][0], "INVALID SQL"]}):
            with self.assertRaises(sqlite3.Error):
                self.read(cid)
        self.assertEqual(self.read(cid)["id"], cid)

    def test_history_permission_withdrawn_mid_answer(self):
        cid = self.new()
        self.allow("read", "write")
        started, resume = threading.Event(), threading.Event()
        def delayed(*args):
            started.set()
            resume.wait(10)
            return "Must not be committed"
        self.chat.side_effect = delayed
        self.addCleanup(resume.set)
        # Wait for both the send acknowledgment and entry into inference.
        # Earlier revocation can correctly reject the acknowledgment itself.
        self.phone(op="send", token=token(), id=cid, rev=1, text="Sample")
        self.assertTrue(started.wait(5))
        self.allow()
        resume.set()
        row = self.finish(cid)
        self.assertEqual(row["turns"][-1]["status"], "interrupted")
        self.assertNotIn("Must not", str(row))
        with self.assertRaises(Rejected):
            self.phone(op="read", id=cid)

    def test_profile_restriction_and_untouched_memory(self):
        profile = self.root/"profile"
        profile.touch(mode=0o600)
        profile.write_text("Fixture")
        cid = self.new("profile")
        self.send(cid)
        self.assertEqual(self.chat.call_args.args[1]["preferences"], "Fixture")
        self.allow("read", "write", "organize")
        with self.assertRaises(Rejected):
            self.phone(op="create", token=token(), source="profile")
        self.db.set_access(self.gen, ["profile"])
        self.assertEqual(self.phone(op="list")["items"][0]["id"], cid)
        self.db.set_access(self.gen, [])
        self.assertEqual(self.phone(op="list", query="旅行")["items"], [])
        with self.assertRaises(Rejected):
            self.phone(op="read", id=cid)
        self.store.request(dict(op="clear", confirm="personal"))
        self.assertEqual(profile.read_text(), "Fixture")

    def test_native_temporary_explicit_opt_out(self):
        import desktop
        with patch("desktop.profile") as profile, patch("desktop.Memory.load") as load, patch("desktop.emit"):
            desktop.Session().handle(dict(action="ask", text="Test", scope="personal", personalContext=False))
            profile.assert_not_called()
            load.assert_not_called()
            self.assertEqual(self.chat.call_args.args[1], {"question": "Test", "history": []})

    def test_long_chat(self):
        cid = self.new()
        with self.store.connect(True) as db:
            db.executemany("""INSERT INTO turns(chat,id,question,answer,status,created)
                VALUES(?,?,?,?,'completed',1)""",
                           ((cid, token(), str(i), "春"*300) for i in range(2000)))
            pairs = history.recent(db, cid)
            self.assertEqual(pairs[-1][0], "1999")
            self.assertLess(len(pairs), 10)
            self.assertLessEqual(len(json.dumps(pairs, ensure_ascii=False).encode()), 6000)
            db.execute("UPDATE turns SET answer=? WHERE question='1999'", ("春\n"*8000,))
            clipped = history.recent(db, cid, 3000)
            self.assertTrue(clipped[0][1])
            self.assertLessEqual(len(json.dumps(clipped, ensure_ascii=False).encode()), 3000)
        self.assertEqual(len(self.read(cid)["turns"]), history.PAGE)
        self.assertEqual(self.store.request(dict(op="list", query="1999"))["items"][0]["match"], 2000)

    def test_stream_hidden_reasoning(self):
        events = []
        result = model.Stream(events.append).read([
            b'{"message":{"content":"<thi"}}', b'{"message":{"content":"nk>hidden</thi"}}',
            b'{"message":{"content":"nk>Visible"},"done":true}'])
        self.assertEqual("".join(events), "Visible")
        self.assertEqual(result["message"]["content"], "Visible")
