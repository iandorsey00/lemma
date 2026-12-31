"""Signing tests use disposable keys and a local bare repository."""
from pathlib import Path
import shutil
import subprocess
import unittest


class ReleaseAuthorityTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node") and Path("/usr/bin/ssh-keygen").exists(),
                         "Node and OpenSSH required")
    def test_authority(self):
        for script in ("server.mjs", "prepare.mjs", "review.js"):
            subprocess.run(["node", "--check", "authority/" + script], check=True)
        subprocess.run(["node", "--test", "authority/test.mjs"], check=True, timeout=90)
