import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import local_intelligence
import conversation
import desktop


class DesktopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        profile = self.root / ".profile"
        profile.write_text("Private preference")
        profile.chmod(0o600)
        prefs = patch.object(conversation, "PROFILE", profile)
        prefs.start()
        self.addCleanup(prefs.stop)
        self.session = desktop.Session()

    def send(self, action="ask", scope="personal", **kwargs):
        with patch("sys.stdout", new=io.StringIO()) as stream:
            self.session.handle(dict(action=action, scope=scope, **kwargs))
            return [json.loads(line) for line in stream.getvalue().splitlines()]

    @patch("local_intelligence.request")
    def test_conversational_defaults(self, request):
        request.return_value = {"message": {"content": "OK"}}
        self.send(text="Hello")
        self.assertEqual(request.call_args.args[1]["model"], "qwen3.5:27b")
        self.assertTrue(request.call_args.args[1]["stream"])
        with (
            patch("sys.argv", ["local_intelligence", "chat", "--no-profile", "--no-memory"]),
            patch("builtins.input", side_effect=["Test", "/bye"]),
            patch("sys.stdout", io.StringIO()),
        ):
            local_intelligence.main()
        self.assertEqual(request.call_args.args[1]["model"], "qwen3.5:27b")
        self.assertEqual(local_intelligence.ACTIVE_MODEL.get(), "qwen3.5:9b")

    def test_stream_and_sources(self):
        (self.root / "sample.md").write_text("Marker is 青.")

        def response(*args):
            return local_intelligence.ACTIVE_STREAM.get().read(
                [
                    b'{"message":{"content":"Test "}}',
                    b'{"message":{"content":"[1]"},"done":true}',
                ]
            )

        with patch("local_intelligence.request", side_effect=response):
            events = self.send(text="Read sample.md", folder=str(self.root))
        self.assertEqual("".join(e.get("delta", "") for e in events), "Test [1]")
        self.assertEqual(events[-1]["sources"][0]["text"], "Marker is 青.")
        self.assertEqual(events[-1]["answer"], "Test [1]")

    @patch("local_intelligence.chat", return_value="OK")
    def test_scope_and_history(self, model):
        self.send("add", text="Personal", kind="fact")
        self.send(text="question")
        self.assertIn("preferences", model.call_args.args[1])
        self.send(text="work question", scope="work")
        self.assertEqual(
            model.call_args.args[1], {"question": "work question", "history": []}
        )
        self.assertEqual(self.send("memories", scope="work"), [{"memories": []}])

    @patch("local_intelligence.chat", return_value="OK")
    def test_document_visibility(self, model):
        (self.root / "test.md").write_text("Notes")
        self.send("add", text="Private", kind="interest")
        self.send("add", text="Shared", kind="fact", docs=True)
        self.send(text="Read test.md", folder=str(self.root))
        self.assertNotIn("Private", str(model.call_args.args[1]))
        self.assertIn("Shared", str(model.call_args.args[1]))
        self.send(text="New question")
        self.assertEqual(model.call_args.args[1]["history"], [])

    def test_unknown_inputs(self):
        for args in [
            dict(action="shell"),
            dict(text="x", model="other"),
            dict(text="x" * 1001),
            dict(action="add", text="x", kind="other"),
        ]:
            with self.assertRaises(ValueError):
                self.send(**args)

    @patch("local_intelligence.chat", side_effect=ValueError("interrupted"))
    def test_interrupt(self, model):
        with self.assertRaises(ValueError):
            self.send(text="question")
        self.assertIsNone(local_intelligence.ACTIVE_STREAM.get())
        self.assertEqual(self.session.histories[False], [])

    @patch("local_intelligence.chat", return_value="OK")
    def test_custom_reply_identity(self, model):
        directory = self.root / "settings"
        directory.mkdir(mode=0o700)
        config = directory / "personal.json"
        config.touch(mode=0o600)
        config.write_text('{"name":"River","personality":"analytical"}')
        self.assertEqual(self.send(text="hello")[-1]["assistant"], "River")
        self.assertIn("River", model.call_args.args[0])
        self.assertIn("counterargument", model.call_args.args[0])
        self.assertEqual(self.send(text="hello", scope="work")[-1]["assistant"], "Assistant")
        self.assertNotIn("River", str(model.call_args.args))
