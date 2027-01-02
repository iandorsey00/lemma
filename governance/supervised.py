"""Read-only public tag verification and a strictly local, disposable signing drill."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import updater
from scripts.fixtures import updater_071

REMOTE = "https://github.com/iandorsey00/lemma.git"
RELEASES = {
    "v0.7.4": ("713a2c494adcacc0f56c7f6cf6cfa86c4245bb61", "stable",
               "16b5940e3868e93cf058ff5b2ab87211e2bb040026fcce55ab0f280f2d0a9e7f",
               "52e56068dd98b08936f8ddc6e30e5c6436a4547df6d0044a9dbcd74f95271880"),
    "v0.11.0-rc.2": ("123c4857cac8ae6dafd3e69d8da46d415e388543", "rc",
                     "04dae5734d5f12fd6c0868bd6b5ba250a4de2d0c71ca3c4c686520d5b4365d89",
                     "48be1f96def559a4e38dc46e35c2d38981e1f0e1fedc2df49eb103b7965e9626")
}


def require(ok):
    if not ok:
        raise ValueError("Release evidence mismatch")


def git(directory, *args):
    env = dict(PATH=os.environ["PATH"], HOME=str(directory), GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file:https",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_COMMITTER_NAME="Lemma", GIT_COMMITTER_EMAIL="release@example.invalid")
    return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null",
                                    "-c", "http.followRedirects=false", *args],
                                   cwd=directory, env=env, timeout=120, stderr=subprocess.PIPE)


def inspect_source(directory, tag):
    sha, channel, manifest, build = RELEASES[tag]
    raw = git(directory, "cat-file", "blob", sha+":release-manifest.txt")
    script = git(directory, "cat-file", "blob", sha+":scripts/build-mac.zsh")
    require(hashlib.sha256(raw).hexdigest() == manifest and hashlib.sha256(script).hexdigest() == build)
    data = json.loads(raw)
    require(data["version"] == tag and (channel == "rc") == ("-rc." in tag))
    return f"{tag} {channel}\n{sha}\nmanifest {manifest}\nbuild {build}\n{data['en']}\n{data['zh']}"


def verify(directory, tag, oid, pin):
    require(re.fullmatch("[0-9a-f]{40}", oid))
    require(git(directory, "cat-file", "-t", oid) == b"tag\n")
    raw = git(directory, "cat-file", "tag", oid)
    with tempfile.TemporaryDirectory() as tmp:
        if tag == "v0.7.4":
            actual = updater_071.authenticate(raw, tag, pin, Path(tmp))
        else:
            actual = updater.authenticate(raw, tag, pin, Path(tmp), web=True)
    require(actual == RELEASES[tag][0])
    message = raw.split(b"\n\n", 1)[1].split(b"-----BEGIN SSH SIGNATURE-----", 1)[0]
    require(message == (inspect_source(directory, tag)+"\n").encode())


def readback(origin, tag, oid, pin):
    require(re.fullmatch("[0-9a-f]{40}", oid))
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        git(directory, "init", "--bare", "-q")
        git(directory, "fetch", "-q", "--no-tags", "--depth=1", origin, "refs/tags/"+tag)
        require(git(directory, "rev-parse", "FETCH_HEAD").decode().strip() == oid)
        verify(directory, tag, oid, pin)


class Disposable:
    """Trusted test harness only. Never accept a signing key or network remote."""
    def __init__(self, root):
        self.local = root/"sign.git"
        self.pin = root/"test.pub"
        self.origin = root/"fixture.git"
        self.ids = {}
        git(root, "init", "--bare", "-q", str(self.local))
        # Sign only inside a private scratch directory. Destroy the disposable
        # signing files before starting any candidate code or upgrade.
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp)/"test"
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "fixture",
                            "-f", key], check=True, stdin=subprocess.DEVNULL)
            with self.pin.open("xb") as out:
                out.write(key.with_suffix(".pub").read_bytes())
            for tag, (sha, *_) in RELEASES.items():
                git(self.local, "fetch", "-q", "--no-tags", str(ROOT), sha)
                message = inspect_source(self.local, tag)
                packet = Path(tmp)/"message"
                packet.write_text(message+"\n")
                git(self.local, "-c", "gpg.format=ssh", "-c", "user.signingkey="+str(key),
                    "tag", "-s", "--cleanup=verbatim", "-F", str(packet), tag, sha)
                oid = git(self.local, "rev-parse", "refs/tags/"+tag).decode().strip()
                verify(self.local, tag, oid, self.pin)
                self.ids[tag] = oid

    def publish(self, tag, approved):
        oid = self.ids[tag]
        require(approved == oid)
        verify(self.local, tag, oid, self.pin)
        ref = "refs/tags/"+tag
        require(not git(self.local, "ls-remote", "--refs", str(self.origin), ref))
        git(self.local, "push", "--no-follow-tags", str(self.origin), oid+":"+ref)
        # Simulate a lost acknowledgement. Trust only an independent fresh fetch.
        readback(str(self.origin), tag, oid, self.pin)
        print(tag, "supervised fixture verified", oid, flush=True)


def rehearse():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        trial = Disposable(work)
        git(work, "init", "--bare", "-q", str(trial.origin))
        for tag, oid in trial.ids.items():
            trial.publish(tag, oid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    commands.add_parser("rehearse")
    msg = commands.add_parser("message")
    msg.add_argument("tag", choices=RELEASES)
    local = commands.add_parser("check-local")
    local.add_argument("bare_repository", type=Path)
    local.add_argument("tag", choices=RELEASES)
    local.add_argument("object_id")
    local.add_argument("public_pin", type=Path)
    check = commands.add_parser("readback")
    check.add_argument("tag", choices=RELEASES)
    check.add_argument("object_id")
    check.add_argument("public_pin", type=Path)
    args = parser.parse_args()
    if args.operation == "rehearse":
        rehearse()
    elif args.operation == "message":
        print(inspect_source(ROOT, args.tag))
    elif args.operation == "check-local":
        directory = args.bare_repository.resolve(strict=True)
        require(git(directory, "rev-parse", "--is-bare-repository").strip() == b"true")
        require(git(directory, "rev-parse", "refs/tags/"+args.tag).decode().strip() == args.object_id)
        verify(directory, args.tag, args.object_id, args.public_pin.resolve(strict=True))
        print("Verified local object only. No publication authorization.")
    else:
        readback(REMOTE, args.tag, args.object_id, args.public_pin.resolve(strict=True))
        print("Exact tag object, SSH signature, commit, notes, manifest and script verified.")
