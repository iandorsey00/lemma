import subprocess
import tempfile
import unittest
from pathlib import Path
from scripts import updater


class Updates(unittest.TestCase):
    def test_versions(self):
        tags = ["v0.9.1", "v0.10.0", "v1.0.0-beta", "v01.0.0", "v99.0.0^{}", "v1.0.0/a"]
        output = "".join("abc\trefs/tags/" + t + "\n" for t in tags).encode()
        self.assertEqual(updater.newest(output, "v0.8.0"), "v0.10.0")
        self.assertEqual(updater.newest(output, "v1.0.0"), "v1.0.0")
        self.assertEqual(updater.newest(b"", "v1.0.0"), "v1.0.0")

    def test_downgrade(self):
        for value in ("v0.4.0", "v1.0.0", "../bad"):
            with self.assertRaises(ValueError):
                updater.install(value, "v1.0.0", None)

    @unittest.skipUnless(Path("/usr/bin/ssh-keygen").exists(), "requires OpenSSH")
    def test_release_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key = root / "test"
            subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
            commit = "a" * 40
            tag = f"object {commit}\ntype commit\ntag v1.0.0\ntagger Test <test@invalid> 0 +0000\n\nTest\n".encode()
            sig = updater.run("/usr/bin/ssh-keygen", "-Y", "sign", "-n", "git", "-f", key,
                              cwd=root, data=tag)
            pub = key.with_suffix(".pub")
            self.assertEqual(updater.authenticate(tag+sig, "v1.0.0", pub, root), commit)
            with self.assertRaises(ValueError):
                updater.authenticate(tag+sig, "v2.0.0", pub, root)
            with self.assertRaises(subprocess.CalledProcessError):
                updater.authenticate(tag.replace(b"Test", b"Other")+sig, "v1.0.0", pub, root)
