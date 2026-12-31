"""Historical updater functions from 342da1b. Test-only, isolated storage."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

REMOTE = "https://github.com/iandorsey00/lemma.git"
GIT = "/usr/bin/git"

def version(tag):
    if not re.fullmatch(r"v(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", tag):
        raise ValueError("Expected a stable release tag.")
    return tuple(map(int, tag[1:].split(".")))


def run(*args, cwd, data=None, timeout=60):
    env = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", HOME=str(Path.home()),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="https",
               TMPDIR=tempfile.gettempdir(), LC_ALL="C")
    return subprocess.run(args, input=data if data is not None else b"", cwd=cwd,
                          env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=True, timeout=timeout).stdout


def newest(refs, current):
    best = current
    for line in refs.decode().splitlines():
        tag = line.partition("refs/tags/")[2]
        try:
            candidate = version(tag)
        except ValueError:
            continue
        if candidate > version(best):
            best = tag
    return best


def authenticate(raw, tag, key, directory):
    version(tag)
    body, marker, signature = raw.partition(b"-----BEGIN SSH SIGNATURE-----")
    headers = body.split(b"\n\n", 1)[0].splitlines()
    if not marker or len(headers) != 4 or headers[1:3] != [b"type commit", b"tag " + tag.encode()] or not re.fullmatch(rb"object [0-9a-f]{40}", headers[0]):
        raise ValueError("Invalid signed tag.")
    parts = key.read_text().strip().split()
    if len(parts) < 2 or parts[0] != "ssh-ed25519" or not re.fullmatch(r"[A-Za-z0-9+/=]+", parts[1]):
        raise ValueError("Invalid release key.")
    allowed = directory / "signers"
    allowed.write_text("lemma ssh-ed25519 " + parts[1] + "\n")
    sig = directory / "signature"
    sig.write_bytes(marker + signature)
    run("/usr/bin/ssh-keygen", "-Y", "verify", "-f", allowed, "-I", "lemma",
        "-n", "git", "-s", sig, cwd=directory, data=body)
    return headers[0].split()[1].decode()
