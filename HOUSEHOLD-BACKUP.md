# Independent household backup

**Pass only after the encrypted archive is on a different physical Mac and a fresh isolated restore there succeeds.** A second folder, local snapshot, second volume on the same drive, synced folder or checksum alone does not count. A separately encrypted removable drive remains supported by [the existing snapshot procedure](RECOVERY.md) and can also carry the sealed file. No purchase, network share, cloud account or remote login is required.

These are owner procedures for a later authorized backup. For current validation use only the [fictional drill](OWNER-CHECKLIST.md).

## Before exporting

- Use the intended account on each Mac. Check FileVault is on, both are unlocked only under trusted supervision and local free space is sufficient. Use Python 3.12 and trusted GnuPG 2.2+ with no-symkey-cache support. GnuPG is an external prerequisite, not part of macOS or this repository. Do not install anything automatically. Run from a reviewed full kit, never from restored code. Use a long unique random backup passphrase stored separately from both computers and from signing keys. Never send it to Codex.
- Quit the desktop normally. Finish indexing, updates and restores. Quiesce only this account's worker and supervisor using the approved local maintenance procedure. Never use the worker's stop command just to pause it because that revokes access. Avoid any changes to sources until export completes. SQLite handles committed WAL frames but does not provide one transaction across files.
- Require local FileVault-protected temporary storage. No shared or cloud scratch paths. Allow several times the selected data size on both systems. The encrypted package is limited to 16 GiB uncompressed and 20,000 entries. Interrupted staging may leave plaintext in private scratch space. Use the dedicated temporary directory below, exclude it from ordinary backups and remove it after review. Do not claim secure erasure.
- Check the scope below. Never store credentials as approved content. A marker scan for private keys and common GitHub tokens cannot detect arbitrary secrets embedded in private text or images. Stop if uncertain.

## Studio · export

Run in a private terminal, not in a recorded session. Use a new name each time. The exporter requires the installed native app and worker, reads only the current account and never starts them.

```zsh
umask 077
mkdir -p "$HOME/Lemma-Offline"
scratch=$(mktemp -d "$HOME/Lemma-Offline/scratch.XXXXXXXX")
sealed="$HOME/Lemma-Offline/$(date -u +%Y%m%dT%H%M%SZ).gpg"
TMPDIR="$scratch" python3 -IB deployment/portable.py export "$sealed"
```

Record the **ciphertext SHA-256** independently, for example on paper with the backup date and an anonymous account label. Never accept a replacement hash supplied alongside an untrusted file. The program validates a staged restore before sealing with GnuPG symmetric AES-256. A digest receipt and passphrase do not attest to the safety of the original machine or the executables.

## Transport

AirDrop **only the .gpg file** to the verified MacBook user in person. Check the recipient before sending. Keep it outside iCloud and other sync folders. Compare the received file to the independent receipt. Never transfer the staging folder, key files, restore tree or a password alongside it. Disconnect any optional removable media after verification.

## MacBook · verification then restoration

Set sealed to the received local path. Enter the independent digest when prompted. Use the same terminal for both blocks. GnuPG asks for the passphrase separately each time.

```zsh
umask 077
mkdir -p "$HOME/Lemma-Offline"
scratch=$(mktemp -d "$HOME/Lemma-Offline/check.XXXXXXXX")
read -r "sealed?Absolute path to received .gpg file: "
read -r "receipt?Studio SHA-256: "
TMPDIR="$scratch" python3 -IB deployment/portable.py verify "$sealed" --sha256 "$receipt"
```

```zsh
inspection=$(mktemp -d "$HOME/Lemma-Offline/inspection.XXXXXXXX")
TMPDIR="$scratch" python3 -IB deployment/portable.py restore "$sealed" --sha256 "$receipt" --into "$inspection/staged"
```

Verify the date, inventory and expected components privately. Compare counts, both SQLite integrity results, versions and approved document samples against the intended account. The restore path contains a versioned manifest, an inert review file and an account tree. Never launch its app, load an agent, open executables or copy the whole tree into a home directory. Verify code and pins separately against known-good sources. Close the inspection and remove the plaintext scratch and staged copies before any signing session. Retain at least two verified encrypted generations. Rehearse again after material changes and before travel. A MacBook kept beside the Studio still shares physical disaster risk.

## Scope and restoration boundaries

- Reuses the format 2 snapshot and memory validators. Format 1 transport manifest records creation time, scope, hashes and executable bits. Explicit file extraction rebuilds ownership on the receiving Mac without importing archive paths as links. SQLite backup, integrity, foreign-key, schema and disposable migration checks include committed WAL data only. Memory classifications use the existing conservative compatibility rules.
- Includes the native bundle's reviewed files, current worker, recorded rollback with supervisor digest, installed Recovery code, version state and events. For an old worker with no indexed slot, retain one unambiguous previous-*/app. Multiple unindexed slots require manual investigation. No update jobs, launchable plists, caches, agent secrets or inference models. Rebuild LaunchAgents from verified code after authorization.
- Includes scoped identity JSON, logo, wallpapers, model assignments, profile, both memory stores, both conversation databases with sources and references, approved Notes and Documents snapshots. The original external documents and arbitrary local knowledge folders are outside the snapshot. Back those up separately if needed.
- Retains only review data for desktop mode, daily check preference, secondary configuration presence, device key fingerprints, labels, expiration and former grants. Never imports trust.json, pending invitations, pairing keys, binding identities or writable grants. Treat historical grants as potentially revoked. Start offline, verify the latest revocation/deletion record independently, reconcile sensitive data before re-enabling retrieval, recreate the correct account binding, re-pair each intended browser and explicitly reauthorize from zero. An old snapshot cannot identify later revocations.
- If a restore fails, preserve earlier archives, recheck the source receipt, passphrase, disk space, GnuPG and private file permissions. Never replace a working destination. On storage loss restore trusted OS and app first, data second and remote access last. A backup is not a signing-key recovery mechanism.
