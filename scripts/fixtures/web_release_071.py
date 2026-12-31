"""Verbatim FILES, release and package from 342da1b for shallow release checkouts."""
import plistlib
import shutil
from scripts import updater

FILES = ("chat_contract conversation documents identity library_search local_intelligence "
         "memory remote_chat remote_service trusted web_release").split()


def release(repo):
    info = plistlib.loads((repo / "macOS/Info.plist").read_bytes())
    if info["CFBundleIdentifier"] != "local.intelligence.desktop":
        raise ValueError("Unexpected package.")
    tag = "v" + info["CFBundleShortVersionString"]
    updater.version(tag)
    return tag


def package(repo, dest, key, verifier):
    dest.mkdir(mode=0o700)
    for name in FILES:
        shutil.copyfile(repo / (name+".py"), dest / (name+".py"))
    (dest/"scripts").mkdir()
    shutil.copyfile(repo/"scripts/updater.py", dest/"scripts/updater.py")
    shutil.copyfile(repo/"personality.md", dest/"personality.md")
    shutil.copytree(repo/"trusted_phone", dest/"trusted_phone")
    shutil.copyfile(key, dest/"release.pub")
    shutil.copyfile(verifier, dest/"verify-browser")
    (dest/"verify-browser").chmod(0o700)
    (dest/"VERSION").write_text(release(repo))
