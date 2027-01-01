"""The additional pin is data for isolated rehearsal, never an active policy."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_history_policy import ROOT, stage_policy


def stage_candidate_policy(folder):
    current = stage_policy(folder)
    subprocess.run(["git", "apply", ROOT/"policy/license-build.patch"], cwd=folder, check=True)
    return current, (folder/"authority/proposal.mjs").read_bytes()


class LicenseBuildReview(unittest.TestCase):
    def test_only_notice_copy(self):
        original = (ROOT/"scripts/build-mac.zsh").read_bytes()
        history = original.replace(b"cp -X web_release.py ", b"cp -X history.py web_release.py ")
        line = b'cp macOS/Info.plist "$app/Contents/"\n'
        reviewed = history.replace(line, line+b'cp -X LICENSE THIRD_PARTY_NOTICES.md "$res/"\n')
        pin = hashlib.sha256(reviewed).hexdigest().encode()
        self.assertEqual(pin, b'48be1f96def559a4e38dc46e35c2d38981e1f0e1fedc2df49eb103b7965e9626')
        with tempfile.TemporaryDirectory() as tmp:
            current, proposed = stage_candidate_policy(Path(tmp))
        addition = b"    '" + pin + b"',\n"
        self.assertEqual(proposed.count(addition), 1)
        self.assertEqual(proposed.replace(addition, b""), current)
        self.assertNotIn(pin, (ROOT/"authority/proposal.mjs").read_bytes())
