import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import local_intelligence as a


class FolderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "sample"
        self.root.mkdir()
        self.note = self.root / "计划.md"
        self.note.write_text("Friday 星期五")
        self.outside = self.root.parent / "private.txt"
        self.outside.write_text("outside")
        ctx = a.folder(self.root)
        self.fd = ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)

    def test_unicode(self):
        files = a.catalog(self.fd)
        self.assertEqual(a.read(self.fd, files, self.note.name), "Friday 星期五")

    def test_paths(self):
        for path in ("../private.txt", str(self.outside), "./计划.md", "sub/x.md"):
            with self.assertRaises(ValueError):
                a.read(self.fd, a.catalog(self.fd), path)

    def test_exclusions(self):
        for name in (".hidden.txt", "file.pdf", "x\n.md"):
            (self.root / name).touch()
        (self.root / "sub.md").mkdir()
        (self.root / "link.txt").symlink_to(self.outside)
        os.link(self.outside, self.root / "hard.txt")
        os.mkfifo(self.root / "pipe.txt")
        (self.root / "large.md").write_bytes(b"x" * 8193)
        self.assertEqual(list(a.catalog(self.fd)), [self.note.name])

    def test_link_swap(self):
        files = a.catalog(self.fd)
        self.note.unlink()
        self.note.symlink_to(self.outside)
        with self.assertRaises(OSError):
            a.read(self.fd, files, self.note.name)

    def test_binary(self):
        self.note.write_bytes(b"hello\x00")
        with self.assertRaises(ValueError):
            a.read(self.fd, a.catalog(self.fd), self.note.name)

    def test_root(self):
        link = self.root.parent / "link"
        link.symlink_to(self.root)
        for bad in (link, "/", Path.home()):
            with self.assertRaises(ValueError), a.folder(bad):
                pass

    @patch("local_intelligence.chat")
    def test_model(self, chat):
        chat.return_value = "Friday"
        self.assertEqual(a.ask(self.fd, a.catalog(self.fd), "When?"), "Friday")
        self.assertEqual(chat.call_args.args[1]["documents"], {"计划.md": "Friday 星期五"})

    @patch("local_intelligence.chat")
    def test_bad_ids(self, chat):
        for i in range(4):
            (self.root / f"{i}.md").touch()
        for ids in ("[-1]", "[true]", "[99]", '["../private.txt"]', "[1,2,3,4]"):
            chat.return_value = '{"ids":' + ids + '}'
            with self.assertRaises(ValueError):
                a.ask(self.fd, a.catalog(self.fd), "When?")

    def test_terminal_controls(self):
        self.assertEqual(a.display("a\x1b\u202eb"), "ab")
