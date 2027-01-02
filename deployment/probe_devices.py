"""Run only inside the rehearsal's disposable, installed candidate copy."""
import sys
from pathlib import Path

home = Path(sys.argv[1]).resolve()
if home != Path.home().resolve() or not (home/"fixture").is_file():
    raise RuntimeError("Expected disposable account")
sys.path.insert(0, str(home/"Library/Application Support/Lemma/Remote/app"))
from remote_service import DB, refresh_recovery
sys.path.insert(0, str(home))
from remote_settings import manage
from remote_chat import Rejected
from web_release import Offer

primary = DB.check("key")
peer = DB.enroll(DB.invite("Notebook"), "fixture-peer")["generation"]


def status(generation):
    return manage(DB, dict(action="status", generation=generation))


def change(action, **params):
    return manage(DB, dict(action=action, generation=peer, revision=status(peer)["revision"], **params))


assert status(primary)["limit"] == "rc"
assert status(peer)["limit"] == "off"
assert not any(status(peer)[right] for right in ("access", "history", "memory"))
assert not status(peer)["recoveryReady"]
try:
    change("updates", limit="stable")
    raise AssertionError("Legacy supervisor accepted new admin")
except ValueError:
    pass
refresh_recovery()
assert status(peer)["recoveryReady"]
offer = Offer()
try:
    offer.request(DB, primary, "/restore", {})
    raise AssertionError("Single-browser restore allowed while peer exists")
except PermissionError:
    pass
assert change("updates", limit="stable")["limit"] == "stable"
assert status(primary)["limit"] == "rc"
change("revoke")
try:
    DB.check("fixture-peer")
    raise AssertionError("Revocation failed")
except Rejected:
    pass
assert DB.check("key") == primary and len(status(primary)["devices"]) == 1
print("Installed registry preserved original grants and isolated the second pairing", flush=True)
