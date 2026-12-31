"""Exercise the proposed policy in a disposable source copy only."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
PATCH = ROOT/"policy/history-build.patch"


def stage_policy(folder):
    (folder/"authority").mkdir()
    proposal = Path("authority/proposal.mjs")
    shutil.copyfile(ROOT/proposal, folder/proposal)
    subprocess.run(["git", "apply", PATCH], cwd=folder, check=True)
    return (folder/proposal).read_bytes()


class BuildReview(unittest.TestCase):
    def test_only_expected_bundle_addition(self):
        original = (ROOT/"scripts/build-mac.zsh").read_bytes()
        candidate = original.replace(b"cp -X web_release.py ", b"cp -X history.py web_release.py ")
        self.assertNotEqual(candidate, original)
        pin = hashlib.sha256(candidate).hexdigest().encode()
        self.assertEqual(pin, b"6cb58159ae330ed46053d4e5dc33693224e79ec63acdff9350f25b861543adc8")
        current = (ROOT/"authority/proposal.mjs").read_bytes()
        self.assertNotIn(pin, current)
        with tempfile.TemporaryDirectory() as tmp:
            staged = stage_policy(Path(tmp))
        addition = b"    '" + pin + b"',\n"
        self.assertEqual(staged.count(addition), 1)
        self.assertEqual(staged.replace(addition, b""), current)
        self.assertNotIn(hashlib.sha256(candidate+b" ").hexdigest().encode(), staged)
