"""Check public tags and locally build only releases signed by the pinned key."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import plistlib

REMOTE = "https://github.com/iandorsey00/lemma.git"
RES = Path(__file__).resolve().parent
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


CHANNELS = ("stable", "rc", "dev")


def web_version(tag):
    base, separator, suffix = tag.partition("-")
    numbers = version(base)
    if not separator:
        return (*numbers, 2, 0)
    match = re.fullmatch(r"(dev|rc)\.(0|[1-9][0-9]{0,8})", suffix)
    if not match:
        raise ValueError("Invalid web version")
    return (*numbers, int(match[1] == "rc"), int(match[2]))


def eligible(tag, channel):
    return web_version(tag)[3] >= 2 - CHANNELS.index(channel)


def latest_web(refs, current, channel):
    best = current
    for line in refs.decode().splitlines():
        tag = line.partition("refs/tags/")[2]
        try:
            if eligible(tag, channel) and web_version(tag) > web_version(best):
                best = tag
        except ValueError:
            continue
    return best


def authenticate(raw, tag, key, directory, *, web=False):
    (web_version if web else version)(tag)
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


def install(tag, current, tmp):
    if version(tag) <= version(current):
        raise ValueError("Not a newer version.")
    app = Path.home() / "Applications/Lemma.app"
    if app.is_symlink() or app.resolve() != RES.parents[1]:
        raise ValueError("Install in user Applications first.")
    repo = tmp / "src"
    run(GIT, "init", "-q", repo, cwd=tmp)
    run(GIT, "fetch", "--depth=1", "--no-tags", REMOTE, "refs/tags/" + tag,
        cwd=repo, timeout=120)
    raw = run(GIT, "cat-file", "tag", "FETCH_HEAD", cwd=repo)
    commit = authenticate(raw, tag, RES / "release.pub", tmp)
    run(GIT, "checkout", "--detach", commit, cwd=repo)
    # Use the Python interpreter already selected at installation.
    tools = tmp / "bin"
    tools.mkdir()
    (tools / "python3").symlink_to(Path(sys.executable).resolve())
    env = dict(PATH=str(tools)+":/usr/bin:/bin:/usr/sbin:/sbin", HOME=str(tmp),
               TMPDIR=str(tmp), LOCAL_INTELLIGENCE_BUILD_DIR=str(tmp / "out"))
    for cmd in [[sys.executable, "-B", "-m", "unittest"],
                ["/bin/zsh", "scripts/build-mac.zsh"],
                ["/bin/zsh", "scripts/test-mac.zsh"]]:
        subprocess.run(cmd, cwd=repo, env=env, timeout=600, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    new = tmp / "out/Lemma.app"
    res = new / "Contents/Resources"
    (res / "python-path").write_text(str(Path(sys.executable).resolve()) + "\n")
    shutil.copyfile(RES / "release.pub", res / "release.pub")
    info = plistlib.loads((new / "Contents/Info.plist").read_bytes())
    if info["CFBundleIdentifier"] != "local.intelligence.desktop" or "v"+info["CFBundleShortVersionString"] != tag:
        raise ValueError("Version mismatch.")
    run("/usr/bin/codesign", "--force", "--sign", "-", new, cwd=tmp)
    run("/usr/bin/codesign", "--verify", "--strict", new, cwd=tmp)
    backups = Path.home() / "Library/Application Support/Lemma/Backups"
    backups.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(dir=backups)) / "previous.app"
    app.rename(backup)
    try:
        new.rename(app)
        run("/usr/bin/codesign", "--verify", "--strict", app, cwd=tmp)
    except BaseException:
        if app.exists():
            app.rename(backup.parent / "failed.app")
        backup.rename(app)
        raise


def main():
    os.umask(0o077)
    current = "v"+plistlib.loads((RES.parent/"Info.plist").read_bytes())["CFBundleShortVersionString"]
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        if sys.argv[1:] == ["check"]:
            refs = run(GIT, "ls-remote", "--tags", "--refs", REMOTE, cwd=tmp, timeout=25)
            print(newest(refs, current))
        elif len(sys.argv) == 3 and sys.argv[1] == "install":
            install(sys.argv[2], current, tmp)
        else:
            raise ValueError("Unknown operation.")


if __name__ == "__main__":
    main()
