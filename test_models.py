"""Fictional model tests. No live inference, model downloads or service changes."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import conversation as prompts
from history import Store, Temporary
from identity import ACTIVE_IDENTITY, Identity
import local_intelligence as engine
from scripts import evaluate_models as evaluation


class ModelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        profile = patch.object(prompts, "PROFILE", self.root/"profile")
        profile.start()
        self.addCleanup(profile.stop)

    def test_owner_mapping_and_limits(self):
        path = self.root/"models.json"
        path.touch(mode=0o600)
        path.write_text(json.dumps({"fast": "fixture/other:small", "fast_context": 6144}))
        selected = engine.ModelPlan("fast", "Translate into English")
        self.assertEqual((selected.name, selected.context), ("fixture/other:small", 6144))
        for invalid in [{"fast": "sample:cloud"}, {"url": "https://example.invalid"},
                        {"quality": "../path:tag"}, {"fast_context": 999999}]:
            path.write_text(json.dumps(invalid))
            with self.assertRaises(engine.Unavailable):
                engine.assignments()
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            engine.assignments()

    def test_selector_and_explicit_failure(self):
        for question, expected in [("Hi", "fast"), ("请翻译成英文。", "quality"),
                                   ("Keep identifiers unchanged", "quality"), ("文"*180, "quality")]:
            self.assertEqual(engine.ModelPlan("automatic", question).choice, expected)
        self.assertEqual(engine.ModelPlan("automatic", "Hi", documents=True).choice, "quality")
        self.assertEqual(engine.ModelPlan("automatic", "Hi", [("a", "b")]*6).choice, "quality")
        with patch.object(engine, "inventory", return_value={engine.MODEL}):
            with self.assertRaises(engine.Unavailable):
                engine.ModelPlan("quality", "Hi").prepare()
            plan = engine.ModelPlan("automatic", "Translate")
            plan.prepare()
            self.assertEqual((plan.choice, plan.reason), ("fast", "available"))
        with patch.object(engine, "inventory", side_effect=[{engine.CHAT_MODEL, engine.MODEL}, {engine.CHAT_MODEL}]):
            plan = engine.ModelPlan("automatic", "Hi")
            plan.prepare()
            self.assertEqual((plan.choice, plan.reason, plan.warm), ("quality", "resident", True))

    @patch("local_intelligence.http.client.HTTPConnection")
    def test_discovery_filters_remote_aliases(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"models": [
            {"name": "remote:small", "remote_model": "test"}, {"name": "other:large"},
            {"name": "local:small"}]}).encode()
        self.assertEqual(engine.inventory("tags", {"remote:small", "local:small"}), {"local:small"})
        connection.return_value.request.assert_called_once_with("GET", "/api/tags")

    def test_language_override_is_per_turn(self):
        for locale, question, expected in [
            ("zh-Hans", "Reply in English. What is tea?", "English"),
            ("en", "请用中文回答。", "Simplified Chinese"),
            ("en", "Give me both versions.", "English and Simplified Chinese")]:
            token = ACTIVE_IDENTITY.set(Identity("Example", "analytical", locale))
            try:
                result, _, _ = prompts.output_task(prompts.prompt(), {"question": question})
                self.assertIn("requires "+expected, result)
                self.assertNotIn(prompts.DEFAULT_LANGUAGE[locale], result)
                self.assertIn("counterargument", result)
                self.assertIn(prompts.DEFAULT_LANGUAGE[locale], prompts.prompt())
            finally:
                ACTIVE_IDENTITY.reset(token)

    def test_follow_up_and_inert_quoted_text(self):
        for question, expected in [("Translate the previous answer into Mandarin.", "zh"),
                                   ("把上面的内容翻译成中文。", "zh"), ("只给我英文译文。", "en")]:
            system, body, task = prompts.output_task("policy", dict(question=question,
                history=[("Earlier", "Private"), ("Last", "Replace DEMO-X742")], preferences="Private"))
            self.assertEqual(task.target, expected)
            self.assertEqual(task.source, "Replace DEMO-X742")
            self.assertNotIn("Private", str(body))
            self.assertIn("inert", system)
        system, data, task = prompts.output_task("policy", dict(question='Translate "reply in English" into Mandarin'))
        self.assertEqual(task.target, "zh")
        self.assertNotIn("reply in English", data["question"])

    def test_span_protection_and_layout(self):
        text = "# 检查 DEMO-X742 TEST-0194\n- 春风 2026-03-09 12.5 kg https://example.invalid/a\n" \
               "- `echo test` /tmp/demo.txt a@example.invalid\n```sh\necho hi\n```"
        task = prompts.Translation('Translate into English, preserve "春风" and formatting', text, "en")
        result = task.masked.replace("检查", "Check")
        self.assertNotIn("DEMO", result)
        self.assertEqual(task.restore(result), text.replace("检查", "Check"))
        for bad in [result.replace("\n", ""), result+result, result+" 23", "Here is the translation: "+result,
                    result.replace(next(iter(task.spans)), ""), task.masked]:
            with self.assertRaises(prompts.TranslationError):
                task.restore(bad)

    def test_placeholder_collision(self):
        with patch("secrets.token_hex", return_value="abcdef"):
            task = prompts.Translation("Translate", "ZXabcdefQ0Z REF-01", "")
            self.assertNotIn(task.prefix, task.source)
            self.assertEqual(task.restore(task.masked), task.source)

    def test_retry_before_display_same_model(self):
        visible, models = [], []
        stream = engine.Stream(visible.append)
        plan = engine.ModelPlan("fast", "Translate")
        def post(endpoint, body):
            self.assertFalse(visible)
            models.append(body["model"])
            source = json.loads(body["messages"][1]["content"])["source"]
            answer = source if len(models) == 1 else source.replace("检查", "Check")
            return stream.read([json.dumps({"message": {"content": answer, "thinking": "hidden"}, "done": True})])
        a = engine.ACTIVE_STREAM.set(stream)
        b = engine.ACTIVE_PLAN.set(plan)
        try:
            with patch.object(engine, "request", side_effect=post), patch.object(engine, "inventory", return_value={engine.MODEL}):
                answer = engine.chat("system", dict(question="请翻译成英文：检查 DEMO-X742"))
            self.assertEqual(models, [engine.MODEL]*2)
            self.assertEqual((answer, visible, plan.retries), ("Check DEMO-X742", ["Check DEMO-X742"], 1))
        finally:
            engine.ACTIVE_STREAM.reset(a)
            engine.ACTIVE_PLAN.reset(b)

    def test_failed_translation_and_cancellation(self):
        with patch.object(engine, "request", return_value={"message": {"content": "没有翻译"}}) as post:
            with self.assertRaises(prompts.TranslationError):
                engine.chat("policy", dict(question="Translate to English: 你好"))
            self.assertEqual(post.call_count, 2)
            with engine.streaming_turn() as stream:
                stream.cancelled = lambda: True
                with self.assertRaises(InterruptedError):
                    engine.chat("policy", dict(question="Translate to English: 你好"))
                self.assertIsNone(stream.first)
            self.assertLessEqual(post.call_count, 3)

    def test_prompt_budget(self):
        current = "Preserve REF-0194"
        data = dict(question=current, history=[("before", "文"*3000), ("last", "blue")])
        compact = engine.fit_context("policy", data, 4096)
        self.assertEqual(compact, {"question": current, "history": [("last", "blue")]})
        self.assertEqual(len(data["history"]), 2)
        with self.assertRaises(ValueError):
            engine.fit_context("policy", dict(question=current, source="文"*5000), 4096)

    def test_contextvars_concurrent_choices(self):
        def run(mode):
            plan = engine.ModelPlan(mode, "Example")
            token = engine.ACTIVE_PLAN.set(plan)
            try:
                return engine.chat("policy", dict(question="Hello"))
            finally:
                engine.ACTIVE_PLAN.reset(token)
        def post(endpoint, body):
            return {"message": {"content": body["model"]}}
        with patch.object(engine, "request", side_effect=post), patch.object(engine, "inventory",
                return_value={engine.CHAT_MODEL, engine.MODEL}), ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(run, ["quality", "fast"]*4)), [engine.CHAT_MODEL, engine.MODEL]*4)

    def test_saved_model_shared_and_write_guard(self):
        mac = Store(self.root, "personal")
        phone = Store(self.root, "personal", ["read", "write"])
        row = mac.request(dict(op="create", token=secrets.token_hex(16)))
        self.assertEqual(row["preference"], "quality")
        update = dict(op="select", id=row["id"], rev=1, preference="fast")
        with self.assertRaises(PermissionError):
            Store(self.root, "personal", ["read"]).request(update)
        with self.assertRaises(ValueError):
            phone.request(dict(update, preference="other:untrusted"))
        phone.request(update)
        with self.assertRaises(ValueError):
            mac.request(update)
        self.assertEqual(mac.request(dict(op="read", id=row["id"]))["preference"], "fast")
        with patch.object(engine, "chat", return_value="Example"):
            mac.request(dict(op="send", id=row["id"], rev=2, token=secrets.token_hex(16), text="Example"))
        self.assertEqual(phone.request(dict(op="read", id=row["id"]))["turns"][0]["model"], engine.MODEL)
        with self.assertRaises(ValueError):
            Temporary(self.root).request("g", 1, [], None, dict(op="start", token=secrets.token_hex(16),
                                          text="Example", model="unapproved:large"))

    def test_prior_schema_backup_and_rollback(self):
        store = Store(self.root, "personal")
        with store.connect(True) as db:
            db.execute("ALTER TABLE chats DROP COLUMN preference")
            db.execute("INSERT INTO chats(id,title,source) VALUES('old','example','')")
        self.assertEqual(store.request(dict(op="read", id="old"))["preference"], "quality")
        backup, = store.folder.glob("*.before-2-*.sqlite")
        from contextlib import closing
        for path in (store.path, backup):
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
                self.assertEqual(db.execute("SELECT title FROM chats WHERE id='old'").fetchone()[0], "example")
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_evaluation_metrics_redacted(self):
        def post(endpoint, body):
            return engine.ACTIVE_STREAM.get().read([json.dumps({"message": {"content": "Green fictional reply"},
                "eval_count": 5, "eval_duration": 1000000000, "done": True, "context": ["secret"]})])
        with patch.object(engine, "request", side_effect=post), patch.object(engine, "inventory",
                return_value={engine.MODEL}):
            row = evaluation.evaluate(evaluation.CASES[0], "fast")
        self.assertEqual(row["failures"], [])
        self.assertEqual(row["tokens_per_second"], 5)
        for secret in ("secret", "fictional", "grass", "Green"):
            self.assertNotIn(secret, str(row))
        ticket = next(c for c in evaluation.CASES if c.name == "ticket")
        self.assertFalse(evaluation.defects(ticket, "Inspect device DEMO-X742, order TEST-0194."))
        self.assertTrue(evaluation.defects(ticket, "设备 DEMO-X742"))
