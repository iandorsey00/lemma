import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import local_intelligence
from documents import PDF_TOOL, chunks
from library_search import collect, Index, Passage


def pdf():
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
        "/Resources << /Font << /F 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    stream = "BT /F 14 Tf 20 200 Td (Cobalt) Tj ET"
    objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    data = "%PDF-1.4\n"
    table = "xref\n0 6\n0000000000 65535 f \n"
    for i, obj in enumerate(objects, 1):
        table += f"{len(data):010} 00000 n \n"
        data += f"{i} 0 obj\n{obj}\nendobj\n"
    return (
        data
        + table
        + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{len(data)}\n%%EOF"
    ).encode()


def office(files):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as book:
        for name, text in files.items():
            book.writestr(name, text)
    return buf.getvalue()


class SearchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "sample"
        self.root.mkdir()

    def scan(self, *args):
        with local_intelligence.folder(self.root) as fd:
            return collect(fd, *args)

    def test_recursive(self):
        for n in ["Notes", ".hidden", "Secret"]:
            (self.root / n).mkdir()
            (self.root / n / "x.md").write_text("hello")
        (self.root / "escape").symlink_to(self.root.parent)
        (self.root / "link.txt").symlink_to(self.root / "Notes/x.md")
        os.mkfifo(self.root / "pipe.txt")
        self.assertEqual(self.scan()[0], [])
        self.assertEqual(self.scan(True, {"secret"})[2], ["Notes/x.md"])

    def test_large_text(self):
        p = self.root / "release.txt"
        p.write_text("line\n" * 3000 + "Ultramarine")
        index = Index(self.scan()[0])
        self.assertIn("line 3001", index.rank("ultramarine")[0].location)
        self.assertEqual(index.rank("release.txt")[0].name, p.name)
        self.assertEqual(index.rank("orange"), [])

    def test_malformed(self):
        (self.root / "bad.docx").write_bytes(b"oops")
        (self.root / "bad.txt").write_bytes(b"\0")
        (self.root / "ok.md").write_text("hello")
        passages, skipped, _ = self.scan()
        self.assertEqual(len(skipped), 2)
        self.assertEqual(len(passages), 1)

    @unittest.skipUnless(Path(PDF_TOOL).exists(), "requires Homebrew Poppler")
    def test_pdf(self):
        self.assertEqual(list(chunks(".pdf", pdf())), [("page 1", "Cobalt")])

    def test_word(self):
        doc = office(
            {
                "word/document.xml": '<w:document xmlns:w="urn:w"><w:p><w:r><w:t>你好</w:t></w:r></w:p></w:document>'
            }
        )
        self.assertEqual(list(chunks(".docx", doc)), [("paragraph 1", "你好")])

    def test_excel(self):
        doc = office(
            {
                "xl/workbook.xml": '<workbook xmlns:r="urn:r"><sheet name="Plan" r:id="s"/></workbook>',
                "xl/_rels/workbook.xml.rels": '<rels><rel Id="s" Target="worksheets/sheet1.xml"/></rels>',
                "xl/sharedStrings.xml": "<sst><si><t>Cobalt</t></si></sst>",
                "xl/worksheets/sheet1.xml": '<sheet><row r="4"><c r="A4" t="s"><v>0</v></c><c r="B4"><v>12</v></c></row></sheet>',
            }
        )
        self.assertEqual(
            list(chunks(".xlsx", doc)), [("Plan row 4", "A4=Cobalt | B4=12")]
        )

    def test_semantic_cache(self):
        a, b = [1, 0] + [0] * 1022, [0, 1] + [0] * 1022
        request = Mock(
            side_effect=[
                {"embeddings": [a, b]},
                {"embeddings": [b]},
                {"embeddings": [a]},
            ]
        )
        index = Index(
            [Passage("a.md", "line 1", "car"), Passage("b.md", "line 1", "boat")],
            request,
        )
        self.assertEqual(index.rank("ship")[0].name, "b.md")
        self.assertEqual(index.rank("vehicle")[0].name, "a.md")
        self.assertEqual(request.call_count, 3)

    @patch("local_intelligence.chat", return_value="Friday [1]")
    def test_citation(self, chat):
        index = Index([Passage("n.md", "page 3", "meeting Friday")])
        self.assertIn("[1] n.md · page 3", local_intelligence.answer(index, "meeting?", []))
        self.assertIn("friendly", chat.call_args.args[0])
        self.assertIn("Hi!", local_intelligence.answer(index, "Hello!", []))
        self.assertEqual(chat.call_count, 1)

    @patch("local_intelligence.chat")
    def test_no_evidence(self, chat):
        self.assertIn("couldn't find", local_intelligence.answer(Index([]), "meeting?", []))
        chat.assert_not_called()

    def test_unicode_search_and_exclusion(self):
        (self.root / "cafe\u0301.md").write_text("会议安排在星期五")
        self.assertEqual(self.scan(False, ["CAFÉ.md"])[0], [])
        self.assertTrue(Index(self.scan()[0]).rank("会议在哪天？"))

    @patch("local_intelligence.chat", return_value="OK")
    def test_clear(self, chat):
        (self.root / "sample.md").write_text("Friday meeting")
        with (
            patch(
                "sys.argv",
                [
                    "local_intelligence",
                    str(self.root),
                    "chat",
                    "--brief",
                    "--no-memory",
                    "--no-profile",
                ],
            ),
            patch(
                "builtins.input", side_effect=["Friday", "/clear", "meeting", "/bye"]
            ),
            patch("sys.stdout", new=io.StringIO()),
        ):
            local_intelligence.main()
        self.assertEqual(chat.call_args.args[1]["history"], [])
        self.assertIn("three short sentences", chat.call_args.args[0])

    def test_greeting(self):
        self.assertIn("Hi!", local_intelligence.answer(Index([]), "Hi Assistant!", []))

    @unittest.skipUnless(
        os.environ.get("LOCAL_INTELLIGENCE_LIVE") == "1", "opt-in local Ollama integration"
    )
    def test_live(self):
        index = Index(
            [Passage("sample.md", "line 1", "The project marker is TULIP-286.")],
            local_intelligence.request,
        )
        reply = local_intelligence.answer(index, "What is the project marker?", [], True)
        self.assertIn("TULIP-286", reply)
        self.assertIn("[1] sample.md · line 1", reply)
