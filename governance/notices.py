"""Assemble unsigned local review packages exclusively from pinned public Git blobs."""
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

BOOT = "08a682e4c47ed8fd055b5981cba7bf962bd803c6"
RC = "b659840317200d9de28ffd769dde7c391c091795"
DIGESTS = {
    "LICENSE": "5b6145039e300d1c13d095b0cc9e4a6170d70a754f5a3d5dc94595eba6770375",
    "THIRD_PARTY_NOTICES.md": "d643f88cccf69524776491ddce88f92f65e6f519965a60efbefea2a4e9db475e",
}


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args],
                                   cwd=Path(__file__).resolve().parents[1])


def assemble(folder):
    notices = {}
    for name, digest in DIGESTS.items():
        data = git("cat-file", "blob", RC + ":" + name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Notice mismatch")
        notices[name] = data
    notices["SCOPE.txt"] = (
        f"Lemma v0.7.3 {BOOT}\nLemma v0.11.0-rc.1 {RC}\n"
        "Keep these notices with every copy. The MIT text applies to project-owned "
        "material. External tools and models are supplied separately. The inventory "
        "describes the RC. The bridge does not include the RC screenshots or mobile artwork. "
        "Unsigned review materials only. Verify signed Git tags independently.\n"
    ).encode()
    # The historical source tree stays byte-for-byte intact inside the outer distribution.
    folder.mkdir(mode=0o700)
    for name, data in notices.items():
        (folder/name).write_bytes(data)
    for label, version, commit in (("bridge", "0.7.3", BOOT), ("candidate", "0.11.0-rc.1", RC)):
        source = git("archive", "--format=zip", f"--prefix=lemma-{version}/", commit)
        with zipfile.ZipFile(folder/f"{label}-review.zip", "x") as package:
            for name, data in notices.items():
                package.writestr(name, data)
            package.writestr("source.zip", source)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Specify a new local review directory")
    assemble(Path(sys.argv[1]))
