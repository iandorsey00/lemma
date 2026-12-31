import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import local_intelligence
import conversation


class ConversationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / ".profile"
        self.file.write_text("Prefer tea.")
        self.file.chmod(0o600)
        prefs = patch.object(conversation, "PROFILE", self.file)
        prefs.start()
        self.addCleanup(prefs.stop)
        (self.root / "notes.md").write_text("Sample marker Honeydew")

    def session(self, lines, args=None):
        if args is None:
            args = [str(self.root), "chat"]
        out = io.StringIO()
        with (
            patch("sys.argv", ["local_intelligence", *args]),
            patch("builtins.input", side_effect=lines + ["/bye"]),
            patch("sys.stdout", out),
            patch("sys.stderr", io.StringIO()),
        ):
            local_intelligence.main()
        return out.getvalue()

    @patch("local_intelligence.collect", side_effect=AssertionError)
    @patch("local_intelligence.chat", return_value="Hello")
    def test_lazy(self, model, collect):
        self.session(
            ["Hi! I'm Sam.", "What do you think?", "/chat summarize the README"]
        )
        collect.assert_not_called()
        self.assertEqual(model.call_count, 3)
        self.assertIn("Hi! I'm Sam.", model.call_args.args[1]["history"][0])
        self.assertEqual(model.call_args.args[1]["preferences"], "Prefer tea.")

    @patch("local_intelligence.chat", return_value="Hello")
    def test_no_folder(self, model):
        out = self.session(
            ["Hi", "/files", "/docs test"], ["chat", "--no-profile", "--no-memory"]
        )
        self.assertNotIn("preferences", model.call_args.args[1])
        self.assertEqual(model.call_count, 1)
        self.assertIn("Start with a folder", out)

    @patch("local_intelligence.chat", side_effect=["Casual", "Honeydew [1]", "Fine"])
    def test_separation_and_sources(self, model):
        out = self.session(
            ["Hello", "Read notes.md", "/sources", "/chat OK", "/clear", "/sources"]
        )
        self.assertEqual(out.count("[1] notes.md · line 1"), 1)
        self.assertIn("No research references yet", out)
        doc = model.call_args_list[1].args[1]
        self.assertNotIn("preferences", doc)
        self.assertEqual(doc["history"], [])
        self.assertNotIn("Honeydew", str(model.call_args.args))
        self.assertNotIn("Passages supplied", out)

    def test_routing(self):
        for q in [
            "What does the roadmap say?",
            "Summarize the README",
            "我的笔记写了什么？",
        ]:
            self.assertTrue(conversation.research_turn(q, False))
        self.assertTrue(conversation.research_turn("What about next year?", True))
        self.assertFalse(conversation.research_turn("What about next year?", False))
        self.assertFalse(conversation.research_turn("Tell me about yourself", True))

    def test_profile_limits(self):
        self.file.write_text("x" * 2049)
        with self.assertRaises(ValueError):
            conversation.profile()
        self.file.unlink()
        self.assertEqual(conversation.profile(), "")
        self.file.symlink_to(self.root / "notes.md")
        with self.assertRaises(OSError):
            conversation.profile()

    @unittest.skipUnless(os.environ.get("LOCAL_INTELLIGENCE_LIVE") == "1", "local Ollama only")
    def test_real_conversation(self):
        out = self.session(
            ["Reply with exactly HELLO-348."], ["chat", "--no-profile", "--no-memory"]
        )
        self.assertIn("HELLO-348", out)

    def test_profile_private(self):
        self.file.chmod(0o644)
        with self.assertRaises(ValueError):
            conversation.profile()
