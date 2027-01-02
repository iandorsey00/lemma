"""Disposable fixtures for the two memory clients and their shared store."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

import conversation
import history
import memory
from remote_chat import Rejected
from remote_settings import manage
from trusted import Registry, Trusted


def token():
    return secrets.token_hex(16)


class Review(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        root = Path(home.name).resolve()
        self.root = root/"remote"
        self.patch(conversation, "PROFILE", root/"config"/"profile")
        self.store = memory.Memory("personal")
        self.mac = history.Store(self.root, "personal")
        self.registry = Registry(self.root)
        self.registry.enroll(self.registry.invite(), "fixture")
        self.worker = Trusted("fixture", "https://fixture.invalid", "Example", None, self.registry)
        self.patch("trusted", "verify", lambda *_: None)
        self.patch(history.model, "inventory", lambda *_: {history.model.CHAT_MODEL})
        self.patch(history.model, "request", lambda *_: {"message":{"content":"I prefer invented claims."}})

    def patch(self, module, name, value):
        target = patch(module+"."+name, value) if isinstance(module, str) else patch.object(module,name,value)
        target.start()
        self.addCleanup(target.stop)

    def change(self, op, **fields):
        return history.review_memory(self.root, "personal", dict(op=op, rev=self.store.raw()["revision"],
                                                                confirm=op, **fields))

    def rows(self):
        return history.review_memory(self.root, "personal", dict(op="list"))["rows"]

    def grant(self, action, values):
        state = manage(self.registry, {"action":"status"})
        manage(self.registry, dict(action=action, generation=state["generation"], revision=state["revision"],
                                   **{action:values}))

    def phone(self, body):
        return self.worker.signed("/memory", json.dumps(body).encode(), "fixture", "sig",
                                  self.worker.challenge()["nonce"])

    def chat(self, text, mode="", client=None):
        client = client or self.mac
        row = client.request(dict(op="create", token=token(), source=mode))
        client.request(dict(op="send", token=token(), text=text, id=row["id"], rev=row["rev"]))
        reply = client.request(dict(op="read", id=row["id"]))
        self.assertEqual(reply["turns"][0]["status"], "completed")
        return reply

    def test_migration_and_interruption(self):
        self.store.run("/remember-docs", "preference: I prefer tea")
        old = self.store.path.read_bytes()
        with patch("memory.os.replace", side_effect=OSError), self.assertRaises(OSError):
            self.change("enable")
        self.assertEqual(old, self.store.path.read_bytes())
        self.change("enable")
        self.assertEqual(self.store.path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            memory.validate_legacy(self.store.raw())
        self.assertTrue(self.rows()[0]["docs"])
        self.change("legacy")
        self.assertEqual(self.store.load()["items"], json.loads(old)["items"])
        self.assertGreater(self.store.load()["revision"], 1)

    def test_invalid_structure(self):
        self.change("enable")
        self.change("add", text="Demo", category="knowledge")
        for update in (dict(schema=3), dict(scope="work"), dict(meta={}), dict(policy="always")):
            with self.assertRaises(ValueError):
                memory.decode(json.dumps(dict(self.store.raw(), **update)), "personal")
        data = self.store.raw()
        data["meta"]["2"]["state"]="approved"
        with self.assertRaises(ValueError):
            memory.validate(data)
        with self.assertRaises(ValueError):
            memory.decode('{"revision":1,"revision":2,"items":{}}', "personal")

    def test_user_only_pending_and_dismissal(self):
        self.chat("Remember that I prefer blue.")
        self.change("enable")
        self.chat("I prefer coffee.")
        self.assertFalse(self.rows())
        self.change("policy", policy="selective")
        self.chat("I prefer coffee.")
        self.chat("I prefer coffee.")
        row, = self.rows()
        self.assertFalse(self.store.load()["items"])
        self.assertNotIn("coffee", self.store.path.read_text())
        self.change("dismiss", id=row["id"])
        self.chat("I prefer coffee.")
        self.assertFalse(self.rows())
        self.chat("我偏好简洁的解释。")
        self.change("mute", id=self.rows()[0]["id"])
        self.chat("I prefer tea.")
        self.assertFalse(self.rows())

    def test_deletion_before_and_after_confirmation(self):
        self.change("enable")
        for keep in (False,True):
            chat = self.chat("Please remember that I prefer tea.")
            row, = self.rows()
            fields = dict(id=row["id"],category="preference",text=row["text"])
            if keep:
                self.change("approve", **fields)
            self.mac.request(dict(op="delete", id=chat["id"], rev=chat["rev"], confirm=chat["id"]))
            if not keep:
                with self.assertRaises(ValueError):
                    self.change("approve", **fields)
                self.assertFalse(self.rows())
        item, = self.rows()
        self.assertEqual((item["source"], item["chat"]), ("confirmed", chat["id"]))
        self.change("forget", id=item["id"])
        self.assertNotIn("tea", self.store.path.read_text())

    def test_temporary_and_source_bound_turns(self):
        self.change("enable")
        self.change("policy", policy="selective")
        for mode in ("profile","memories","inferred"):
            self.chat("I prefer tea.", mode)
        history.respond("personal",self.root,"","","I prefer tea.",[],
                        history.model.ModelPlan("quality","tea"),lambda _:None,lambda:False)
        self.assertFalse(self.rows())
        self.assertEqual(self.store.raw()["revision"],2)

    def test_grants_stale_after_revoke_and_regrant(self):
        self.change("enable")
        self.chat("记住我偏好咖啡。")
        self.grant("access",["memories"])
        with self.assertRaises(Rejected):
            self.phone(dict(op="list"))
        self.grant("memory",["read"])
        self.assertEqual(self.phone(dict(op="list"))["rows"],[])
        self.grant("history",["read"])
        def prepare():
            state = self.phone(dict(op="list"))
            row, = state["rows"]
            return dict(op="approve", confirm="approve", id=row["id"], rev=state["rev"],
                        grant=state["grant"], text=row["text"], category=row["category"])
        with self.assertRaises(Rejected):
            self.phone(prepare())
        self.grant("memory",["read","write"])
        cmd = prepare()
        self.grant("access",[])
        self.grant("access",["memories"])
        for body in (cmd, dict(prepare(),confirm=""), dict(prepare(),scope="work"),
                     dict(prepare(),op="clear",confirm="clear")):
            with self.assertRaises(Rejected):
                self.phone(body)
        cmd = prepare()
        self.phone(cmd)
        with self.assertRaises(Rejected):
            self.phone(cmd)
        self.assertNotIn("chat", self.phone(dict(op="list"))["rows"][0])
        self.assertEqual(len(self.store.load()["items"]),1)

    def test_revoked_immediately_before_store_commit(self):
        self.change("enable")
        self.change("add",text="I prefer tea.",category="preference")
        self.grant("access",["memories"])
        self.grant("memory",["read","write"])
        state = self.phone(dict(op="list"))
        body = dict(op="forget",confirm="forget",id="2",rev=state["rev"],grant=state["grant"])
        original = memory.review
        def revoke(*args):
            self.grant("memory",[])
            return original(*args)
        with patch.object(memory, "review", side_effect=revoke), self.assertRaises(Rejected):
            self.phone(body)
        self.assertEqual(len(self.rows()),1)

    def test_inference_isolation_and_expiration(self):
        self.change("enable")
        self.change("add",text="May enjoy cycling",category="inference")
        self.grant("access", ["memories"])
        self.grant("memory", ["read","write"])
        self.assertFalse(self.phone(dict(op="list"))["rows"])
        self.assertFalse(history.chat.matching_memories("骑行",False))
        self.assertTrue(history.chat.matching_memories("骑行",True))
        self.change("confirm",id="2")
        self.assertTrue(history.chat.matching_memories("骑行",False))
        self.change("edit", id="2", text="May enjoy cycling", category="preference", expires="2031-02-03")
        with patch.object(memory, "today", return_value="2031-02-03"):
            self.assertFalse(history.chat.matching_memories("cycling",False))
            self.assertEqual(self.rows()[0]["state"],"expired")
            with self.assertRaises(ValueError):
                self.change("legacy")

    def test_cross_scope_transparency_and_forget(self):
        self.change("enable")
        self.change("add",text="I prefer coffee",category="preference")
        work = history.Store(self.root,"work")
        self.assertFalse(self.chat("咖啡", "memories", work)["turns"][0]["refs"])
        chat = self.chat("咖啡", "memories")
        self.assertIn("#2", str(chat["turns"][0]["refs"]))
        remote = history.Store(self.root,"personal",["read","export"],["memories"])
        self.change("forget", id="2")
        self.assertFalse(remote.request(dict(op="list"))["items"])
        with self.assertRaises(PermissionError):
            remote.request(dict(op="export",id=chat["id"],rev=chat["rev"]))
        self.assertTrue(self.mac.request(dict(op="read",id=chat["id"]))["unavailable"])

    def test_concurrency_and_supersession(self):
        self.change("enable")
        self.change("add",text="I prefer tea",category="preference")
        self.chat("Remember that I prefer coffee")
        proposal = self.rows()[-1]
        self.assertEqual(proposal["conflicts"],["2"])
        def apply(_):
            try:
                return memory.review(self.store,None,dict(op="pin",id="2",rev=2,confirm="pin"))["ok"]
            except ValueError:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(apply, range(2))),1)
        self.change("approve", id=proposal["id"], text=proposal["text"], category="preference", replace="2")
        self.assertNotIn("I prefer tea", self.store.path.read_text())
        self.assertEqual(self.rows()[0]["replaces"],"2")
        for state in ("archived","outdated"):
            self.change(state,id="4")
            self.assertFalse(self.store.load()["items"])
        self.change("clear")
        self.assertFalse(self.rows())

    def test_explicit_handoff_does_not_save(self):
        self.change("enable")
        with patch.object(history.model, "chat", side_effect=AssertionError):
            answer = self.chat("Remember that I prefer tea.")["turns"][0]["answer"]
            self.assertIn("No memory saved", answer)
            self.assertFalse(self.store.load()["items"])
        self.assertEqual(len(self.rows()),1)
        self.assertIn("Temporary",memory.guidance("Remember that I prefer tea.",False,False))
        self.assertIn("没有更改",memory.guidance("请忘记那个。",True,True))

    def test_invalid_secrets_and_downgrade(self):
        self.change("enable")
        for text in ("password is DEMO", "我的银行卡是示例", "demo API token", "recovery code: SAMPLE"):
            with self.assertRaises(ValueError):
                self.change("add",text=text,category="knowledge")
            with self.assertRaises(ValueError):
                self.store.run("/remember",text)
        self.assertFalse(self.rows())

    def test_cross_language_topic_boundary(self):
        self.store.run("/remember", "I prefer coffee")
        data = self.store.raw()
        data["items"]["1"]["topics"] = ["drinks"]
        self.store.commit(data)
        self.change("enable")
        self.assertFalse(history.chat.matching_memories("咖啡",False))
        self.assertEqual(len(history.chat.matching_memories("drinks",False)),1)


class Corpus(unittest.TestCase):
    def test_bilingual_cases(self):
        from scripts import evaluate_memory as corpus
        cases = [case for case in corpus.CASES if case[0] != "integration"]
        self.assertGreaterEqual(len(cases),50)
        for index, case in enumerate(cases):
            with self.subTest(index=index):
                self.assertFalse(corpus.run(case)["failure"])
