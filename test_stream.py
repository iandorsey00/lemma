import io
import json
from unittest import TestCase
from unittest.mock import patch
import local_intelligence


def event(content="", done=False, **kwargs):
    return (
        json.dumps(
            dict(
                message=dict(content=content, thinking="PRIVATE"), done=done, **kwargs
            ),
            ensure_ascii=False,
        )
        + "\n"
    ).encode()


class StreamTests(TestCase):
    def test_incremental(self):
        out = io.StringIO()

        def lines():
            yield event("你好")
            self.assertEqual(out.getvalue(), "Assistant › 你好")
            yield event("，世界！", True)

        with patch("sys.stdout", out), local_intelligence.streaming_turn() as s:
            r = s.read(lines())
        self.assertEqual(r["message"]["content"], "你好，世界！")
        self.assertEqual(out.getvalue(), "Assistant › 你好，世界！\n")
        self.assertEqual(s.events, 2)
        self.assertLessEqual(s.first, s.end)
        self.assertIsNone(local_intelligence.ACTIVE_STREAM.get())

    def test_boundaries(self):
        text = "Test [shared_preferences]. Hi [1] [99]. [2](example) 你好 [saved_memories].\x1b"
        for size in range(1, len(text) + 1):
            out = io.StringIO()
            with patch("sys.stdout", out), local_intelligence.streaming_turn() as s:
                s.count = 1
                s.read(
                    [event(text[i : i + size]) for i in range(0, len(text), size)]
                    + [event(done=True)]
                )
            self.assertEqual(
                out.getvalue(),
                "Assistant › " + local_intelligence.display(local_intelligence.clean_reply(text, 1)) + "\n",
            )

    def test_errors(self):
        for lines in (
            [event("Hi")],
            [b'{"error":"fail"}'],
            [b"not json"],
            [event(done=True)],
        ):
            with (
                self.assertRaises(ValueError),
                patch("sys.stdout", io.StringIO()),
                local_intelligence.streaming_turn() as s,
            ):
                s.read(lines)
            self.assertIsNone(local_intelligence.ACTIVE_STREAM.get())

    @patch("local_intelligence.request", return_value={"message": {"content": "OK"}})
    def test_opt_out_and_schema(self, req):
        with local_intelligence.streaming_turn(False):
            local_intelligence.chat("system", {})
        self.assertFalse(req.call_args.args[1]["stream"])
        with local_intelligence.streaming_turn():
            local_intelligence.chat("system", {}, {"type": "object"})
        self.assertFalse(req.call_args.args[1]["stream"])
        with local_intelligence.streaming_turn():
            local_intelligence.chat("system", {})
        self.assertTrue(req.call_args.args[1]["stream"])

    @patch("local_intelligence.http.client.HTTPConnection")
    def test_cancel_and_retry(self, conn):
        def interrupted():
            yield event("unfinished")
            raise KeyboardInterrupt()

        class Reply:
            status = 200

            def __init__(self, rows):
                self.rows = rows

            def __iter__(self):
                return iter(self.rows)

        conn.return_value.getresponse.side_effect = [
            Reply(interrupted()),
            Reply([event("complete", True)]),
        ]
        out = io.StringIO()
        with (
            patch("sys.argv", ["local_intelligence", "chat", "--no-memory", "--no-profile"]),
            patch("builtins.input", side_effect=["first", "second", "/bye"]),
            patch("sys.stdout", out),
        ):
            local_intelligence.main()
        self.assertEqual(conn.return_value.close.call_count, 2)
        self.assertEqual(out.getvalue().count("Assistant › complete"), 1)
        body = json.loads(conn.return_value.request.call_args.args[2])
        self.assertEqual(json.loads(body["messages"][1]["content"])["history"], [])
