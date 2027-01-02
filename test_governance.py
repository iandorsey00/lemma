"""Local disposable fixtures only."""
import hashlib
import json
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
        templates = protection.preview()
        self.assertEqual(templates, json.loads((ROOT/"governance/disabled-preview.json").read_bytes()))
        history, integrity, owner, immutable, creation = templates
        self.assertEqual(history["conditions"]["ref_name"], {"include":["~ALL"], "exclude":[]})
        self.assertFalse(history["bypass_actors"])
        self.assertEqual({r["type"] for r in history["rules"]}, {"deletion", "non_fast_forward"})
        self.assertEqual(owner["conditions"], integrity["conditions"])
        self.assertEqual(owner["conditions"]["ref_name"]["include"], ["~ALL"])
        self.assertEqual({r["type"] for r in owner["rules"]}, {"creation", "update"})
        self.assertEqual({r["type"] for r in integrity["rules"]},
                         {"pull_request", "required_status_checks"})
        for gate in (owner, creation):
            self.assertEqual(gate["bypass_actors"], [
                dict(actor_type="RepositoryRole", actor_id=5, bypass_mode="always")])
        for rule in templates:
            self.assertEqual(rule["enforcement"], "disabled")
        self.assertFalse(integrity["bypass_actors"] or immutable["bypass_actors"])
        self.assertEqual(creation["conditions"], immutable["conditions"])
        self.assertEqual(creation["rules"], [{"type": "creation"}])
        self.assertEqual({r["type"] for r in immutable["rules"]}, {"update", "deletion"})

    def test_full_history(self):
        if subprocess.check_output(["git", "rev-parse", "--is-shallow-repository"],
                                   cwd=ROOT).strip() == b"true":
            self.skipTest("full history in deployment rehearsal")
        subprocess.run(["node", "governance/verify.mjs"], check=True, cwd=ROOT)
        subprocess.run(["python3", "-IB", "governance/supervised.py", "rehearse"], check=True, cwd=ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"review"
            notices.assemble(dest)
            with self.assertRaises(FileExistsError):
                notices.assemble(dest)
            for label, version, commit in (("bridge", "0.7.4", notices.BOOT),
                                           ("candidate", "0.11.0-rc.2", notices.RC)):
                with zipfile.ZipFile(dest/f"{label}-review.zip") as outer:
                    for name, digest in notices.DIGESTS.items():
                        self.assertEqual(hashlib.sha256(outer.read(name)).hexdigest(), digest)
                    self.assertIn(commit.encode(), outer.read("SCOPE.txt"))
                    with zipfile.ZipFile(io.BytesIO(outer.read("source.zip"))) as source:
                        self.assertEqual(source.comment.decode(), commit)
                        self.assertEqual(source.read(f"lemma-{version}/release-manifest.txt"),
                                         notices.git("show", commit + ":release-manifest.txt"))
