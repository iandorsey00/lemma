"""No signing, production changes or network access."""
import hashlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from governance import notices, protection

ROOT = Path(__file__).resolve().parent


class Governance(unittest.TestCase):
    def test_separate_bypass_scopes(self):
        with self.assertRaises(ValueError):
            protection.preview(15368)
        integrity, owner, immutable, creation = protection.preview(123456)
        for rule in (integrity, owner, immutable, creation):
            self.assertEqual(rule["enforcement"], "disabled")
        self.assertFalse(integrity["bypass_actors"] or immutable["bypass_actors"])
        self.assertEqual(owner["bypass_actors"][0]["bypass_mode"], "pull_request")
        self.assertEqual(creation["conditions"], immutable["conditions"])
        self.assertEqual(creation["rules"], [{"type": "creation"}])
        self.assertEqual(creation["bypass_actors"][0]["actor_id"], 123456)
        self.assertEqual({r["type"] for r in immutable["rules"]}, {"update", "deletion"})

    def test_full_history(self):
        if subprocess.check_output(["git", "rev-parse", "--is-shallow-repository"],
                                   cwd=ROOT).strip() == b"true":
            self.skipTest("full history in deployment rehearsal")
        subprocess.run(["node", "governance/verify.mjs"], check=True, cwd=ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"review"
            notices.assemble(dest)
            with self.assertRaises(FileExistsError):
                notices.assemble(dest)
            with zipfile.ZipFile(dest/"bridge-review.zip") as outer:
                for name, digest in notices.DIGESTS.items():
                    self.assertEqual(hashlib.sha256(outer.read(name)).hexdigest(), digest)
                with zipfile.ZipFile(io.BytesIO(outer.read("source.zip"))) as source:
                    self.assertEqual(source.comment.decode(), notices.BOOT)
                    self.assertEqual(source.read("lemma-0.7.3/release-manifest.txt"),
                                     notices.git("show", notices.BOOT + ":release-manifest.txt"))
