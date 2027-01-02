"""The additional pin is data for isolated rehearsal, never an active policy."""
import hashlib
import shutil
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

    @unittest.skipUnless(shutil.which('zsh') and shutil.which('shasum'),
                         "requires zsh and shasum")
    def test_documented_zsh_review(self):
        guide = (ROOT/"policy/README.md").read_text()
        command = guide.split("```zsh\n", 1)[1].split("```", 1)[0]
        candidate = "b659840317200d9de28ffd769dde7c391c091795"
        baseline = "34c119cca6354647cfeab062e6d3ccf80cbc2794"
        self.assertIn(f'CANDIDATE = "{candidate}"', (ROOT/"deployment/rehearse.py").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=tmp, text=True).strip()

            def review(pin):
                config.write_text(f'CANDIDATE = "{pin}"\n')
                return subprocess.run(["zsh", "-f", "-c", command], cwd=tmp,
                                      capture_output=True, text=True)

            git("init", "-q")
            config = Path(tmp)/"deployment/rehearse.py"
            config.parent.mkdir()
            script = Path(tmp)/"scripts/build-mac.zsh"
            script.parent.mkdir()
            script.write_bytes(b"echo fixture\n")
            git("add", "scripts")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "--no-gpg-sign", "-qm", "fixture")
            sha = git("rev-parse", "HEAD")
            # Exercise the published commands even in shallow CI checkouts.
            command = command.replace(candidate, sha).replace(baseline, sha)
            result = review(sha)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.split()[0], hashlib.sha256(script.read_bytes()).hexdigest())
            for invalid in ("", "HEAD", sha[:12], "a"*40):
                self.assertNotEqual(review(invalid).returncode, 0)
            command = command.replace('}:scripts/', '}:missing/')
            self.assertNotEqual(review(sha).returncode, 0)
