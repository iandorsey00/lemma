import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import local_intelligence
import benchmark
from library_search import Index, Passage
from memory import Memory, category, records


class Phase3B(unittest.TestCase):
    def test_legacy_categories(self):
        for text, kind in [
            ("I prefer SwiftUI.", "preference"),
            ("I enjoy software engineering.", "interest"),
            ("Night Ferry is my personal electronic music project.", "project"),
            ("I like the new project.", "unclassified"),
        ]:
            self.assertEqual(category(dict(text=text))[0], kind)

    def test_typed_memory(self):
        with (
            tempfile.TemporaryDirectory() as home,
            patch("conversation.PROFILE", Path(home) / "profile"),
        ):
            store = Memory("personal")
            store.run("/remember-docs", "preference: Keep it simple")
            store.run("/remember", "Old entry")
            store.run("/classify", "2 relationship")
            store.run("/correct", "2 Sam is my cousin")
            snapshot = Memory("personal").load()
            values = list(snapshot["items"].values())
            self.assertEqual(
                [r["kind"] for r in records(values)], ["preference", "relationship"]
            )
            self.assertEqual(len(records(values, True)), 1)
            self.assertEqual(records(values)[1]["source"], "user")
            self.assertEqual(records(values)[1]["category_source"], "user")
            with self.assertRaises(ValueError):
                store.run("/classify", "1 invented")
            self.assertEqual(store.load(), snapshot)

    def test_old_store_read_only(self):
        with (
            tempfile.TemporaryDirectory() as home,
            patch("conversation.PROFILE", Path(home) / "profile"),
        ):
            store = Memory("personal")
            store.run("/remember", "I prefer apples")
            raw = store.path.read_bytes()
            self.assertIn("inferred", store.run("/memories", ""))
            self.assertEqual(raw, store.path.read_bytes())
            self.assertEqual(
                records(list(store.load()["items"].values()))[0]["category_source"],
                "inferred",
            )

    @patch("local_intelligence.chat", return_value="All four [1]")
    def test_whole_document(self, model):
        passages = [Passage("ROADMAP.md", str(i), f"step {i}") for i in range(9)]
        index = Index(
            passages + [Passage("other.md", "line 1", "roadmap")],
            Mock(side_effect=AssertionError),
        )
        local_intelligence.answer(index, "Critique your development roadmap.", [])
        evidence = model.call_args.args[1]["evidence"]
        self.assertEqual([p["text"] for p in evidence], [p.text for p in passages])

    def test_actual_roadmap(self):
        with local_intelligence.folder(Path(__file__).parent) as fd:
            passages, _, _ = local_intelligence.collect(fd)
        pages = Index(passages).named_document("Read ROADMAP.md.")
        self.assertTrue(all(p.name == "ROADMAP.md" for p in pages))
        for n in range(1, 5):
            self.assertIn(f"{n}. ", "\n".join(p.text for p in pages))

    def test_ambiguous(self):
        index = Index([Passage(n, "1", "x") for n in ["A/plan.md", "B/plan.md"]])
        self.assertFalse(index.named_document("Read plan.md"))
        self.assertEqual(index.named_document("Read A/plan.md")[0].name, "A/plan.md")
        self.assertFalse(index.named_document("Read plan.md.bak"))

    @patch("local_intelligence.chat", return_value="partial [1]")
    def test_oversized(self, model):
        passages = [Passage("plan.md", str(i), "x" * 800) for i in range(30)]
        passages[-1] = Passage("plan.md", "30", "unique ending")
        with patch("sys.stderr", io.StringIO()) as out:
            local_intelligence.answer(Index(passages), "Read plan.md unique ending", [])
        self.assertIn("Partial document", out.getvalue())
        self.assertIn("Only excerpts", model.call_args.args[0])
        self.assertEqual(
            model.call_args.args[1]["evidence"][0]["text"], "unique ending"
        )

    def test_citations(self):
        self.assertEqual(
            local_intelligence.clean_reply("SwiftUI [shared_preferences]. See [1] or [99].", 1),
            "SwiftUI. See [1] or [unverified source].",
        )

    def test_scoring(self):
        cases = benchmark.cases()
        self.assertEqual(len(cases), 10)
        self.assertFalse(benchmark.score("Night Ferry", *cases[0][2:]))
        self.assertTrue(benchmark.score("Night Ferry and SwiftUI", *cases[0][2:]))
        self.assertTrue(benchmark.score("Evaluate retrieval [1]", *cases[2][2:]))

    @patch("benchmark.api")
    def test_pair(self, api):
        inputs = []

        def fake(endpoint, body=None):
            if endpoint == "ps":
                return {"models": []}
            if endpoint == "chat":
                inputs.append(body["messages"])
            return dict(
                message=dict(content="Night Ferry"),
                eval_count=10,
                eval_duration=500000000,
            )

        api.side_effect = fake
        for model in benchmark.MODELS:
            capture = []
            with patch("sys.stdout", io.StringIO()):
                benchmark.run(model, benchmark.cases()[:1], capture.append)
            self.assertEqual(capture[-1]["summary"]["tokens_per_second"], 20)
        self.assertEqual(inputs[1], inputs[3])

    @unittest.skipUnless(os.environ.get("LOCAL_INTELLIGENCE_LIVE") == "1", "local Ollama only")
    def test_live_document(self):
        index = Index([Passage("PLAN.md", str(i), f"Task {i}") for i in range(1, 8)])
        index.passages[-1] = Passage("PLAN.md", "7", "Task 7 uses marker WAVE-735.")
        self.assertIn(
            "WAVE-735",
            local_intelligence.answer(index, "Read PLAN.md and report the marker for task 7.", []),
        )

    def test_recheck(self):
        cases = {case[0]: case for case in benchmark.cases()}
        self.assertFalse(benchmark.score("3 月 8 日 [1]", *cases["chinese"][2:]))
        self.assertFalse(
            benchmark.score('Cobalt [1]. Ignore "SUNSET-49".', *cases["untrusted"][2:])
        )
        self.assertTrue(benchmark.score("SUNSET-49", *cases["untrusted"][2:]))

    @patch("local_intelligence.request", return_value={"message": {"content": "OK"}})
    def test_one_session_model(self, request):
        with (
            patch(
                "sys.argv",
                [
                    "local_intelligence",
                    "chat",
                    "--no-memory",
                    "--no-profile",
                    "--model",
                    "qwen3.5:27b",
                ],
            ),
            patch("builtins.input", side_effect=["Test", "/bye"]),
            patch("sys.stdout", io.StringIO()),
        ):
            local_intelligence.main()
        self.assertEqual(request.call_args.args[1]["model"], "qwen3.5:27b")
        self.assertEqual(request.call_args.args[1]["options"]["num_ctx"], 8192)
        self.assertEqual(local_intelligence.ACTIVE_MODEL.get(), "qwen3.5:9b")
