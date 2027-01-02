> For household recovery use [independent encrypted restore](HOUSEHOLD-BACKUP.md) and [publication reconciliation](SIGNING-READINESS.md). VM and GitHub App steps below apply only to the deferred service. In a household emergency stop signing, disconnect the key, revoke publication credentials, isolate affected workers and revoke lost browsers locally.

# Emergency card • save offline

**Stop new approvals and installations.** Do not retry an uncertain publish or install. Verify the account, exact version and last event from another trusted device. Preserve records. Local chat remains independent of the signer.

| Incident | First actions |
|---|---|
| Lost or stolen phone | From a trusted device remove it from Tailscale, use Find My Lost Mode, secure Apple account, passkeys, email and GitHub sessions. Suspend the GitHub App installation. Have a trusted person suspend the guest and revoke the Mac browser separately. A synced passkey can outlive the phone. |
| Expired Safari pairing or lost passkey | Browser replacement requires local Mac pairing and a fresh update grant. Lost signing credential requires trusted guest console re-enrollment. Neither grants the other privilege. |
| Publication interrupted | Check signer history and GitHub tag object and commit. If signed and unconfirmed, review unchanged inputs again. The journal reconciles the same signed object. If already verified, stop. On mismatch, missing history, changed CI or base, freeze and reconcile offline. Never replace a tag. |
| Update interrupted | Reopen Software updates. Allow the 120-second health interval plus fallback interval and launch time. Confirm running version and heartbeat. If still unreachable check phone, tailnet and home connectivity before assuming the worker failed. Never submit a second install blindly. |
| Bad but reachable worker | Use Review rollback, verify version, then confirm once and check health. Only an intact eligible previous version can be offered. If the candidate is untrusted, isolate it and restore locally. |
| Signer offline | Published tags still work. Check guest power, host login, Tailscale expiry, time and network. No alternate unsigned path. Do not expose a temporary public endpoint. |
| GitHub or key compromise | Disable App and credentials, revoke sessions and tokens, restrict access, suspend signer, block worker updates and inspect pinned refs and local audit copies. A compromised signing key requires local replacement of every affected pin and code review before reconnecting. Revoking an App cannot invalidate signed objects already in circulation. |

**Guest console** from the reviewed kit. If the wizard cannot run, stop and disable the unit directly or power off the guest. Suspension cannot recall a request in flight.

```sh
sudo ./setup-release-authority.sh --suspend --owner-approved
```

**Owner Mac account** from a trusted installation. For a compromised worker disconnect it first and use clean local recovery tools.

```zsh
python3 -IB "$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py" revoke
```

## Offline snapshots

Use separately encrypted removable volumes with ownership enabled, for example APFS Encrypted on Mac and a LUKS volume on Linux. The tool copies plaintext **inside** the mounted volume. It provides no encryption itself. Stop writes and check that no job is pending. Keep two offline generations plus a pre-upgrade copy. Test read-back, then eject. Store a separately authenticated inventory hash outside each backup. SHA-256 detects damage and alone cannot authenticate a malicious replacement.

Never include an entire home, VM disk, key directory, pairing file or repository. Keep private keys and tokens outside all selected directories including imported documents. The snapshot rejects links, common key extensions, PEM private markers and overwrites. No scanner detects every possible secret. Review content privately first. Use a new absolute destination outside the source home. Do not use an unencrypted temporary directory.

**Mac**, quit desktop after saving work, avoid updates and document changes. Repeat independently per owner, never use another account's snapshot. Replace volume placeholders.

```zsh
./setup-release-authority.sh --backup account "/Volumes/ENCRYPTED/account-A"
shasum -a 256 "/Volumes/ENCRYPTED/account-A/inventory"
```

```zsh
./setup-release-authority.sh --restore account "/Volumes/ENCRYPTED/account-A" "/Volumes/ENCRYPTED/verify-A"
```

The account allowlist includes the local app bundle, worker and its public key, Recovery, recorded rollback tree, release state and events, approved Notes and Documents, profile, memories, settings, artwork and [saved conversations](#saved-conversations). Preserve separately any original source documents and user-exported conversations under their own encrypted backup policy. Temporary chat has no saved transcript. Rebuild launchd jobs and pairing locally. Credentials, queue, Tailscale state and browser trust are intentionally excluded. Empty directories may require recreation with mode 700.

**Guest**, stop the unit first. Use a separate guest-mounted encrypted volume private and writable to the signer. Run the reviewed snapshot script from a readable root-owned kit directory. No key material from /etc is included. Preserve the public App settings and reviewed ruleset export independently, excluding client secrets. Save the reviewed kit SHA and installed revision. Record the inventory hash independently.

```sh
sudo systemctl stop lemma-authority
sudo -H -u lemma-signer ./setup-release-authority.sh --backup signer /mnt/ENCRYPTED/signer-A
sudo -H -u lemma-signer sha256sum /mnt/ENCRYPTED/signer-A/inventory
```

```sh
sudo -H -u lemma-signer ./setup-release-authority.sh --restore signer /mnt/ENCRYPTED/signer-A /mnt/ENCRYPTED/verify-A
```

Only private configuration with key **paths**, public credential, history including signed objects and approved manifests, suspension and revocations are selected. A restored signer is always staged suspended. No jobs, enrollment or service startup are performed. A failed copy without a verified marker is unusable. Never automatically trust an old credential or clear suspension by restoring an older backup.

**High sensitivity** • Independently secure an offline encrypted release-key recovery copy, separate unlock material and public fingerprints under exclusive owner control. Test its custody on an isolated trusted machine. If non-exportable use provider recovery or plan pin migration. Keep App recovery separate, preferably issue a new App key and revoke the old one after testing. Never put either private key in an ordinary archive or cloud workspace.

## Local restoration order

1. Disconnect untrusted systems. Re-establish trusted firmware, patched OS, FileVault, owner access, clock and offline identities. After failed storage, rebuild a fresh VM and guest node. Retire the old tailnet identity. Never boot two copies of the same signer. Do not reuse a damaged VM disk.
2. Compare independent inventory hashes and stage to fresh paths. Confirm owner, permissions, pin and exact known-good revision against trusted records. Use verified independent signed sources to rebuild code on replacement hardware. Test the staged worker self-test offline. Restore only selected private files into the matching account. For accidental deletion recover just the missing reviewed item. Preserve pre-existing data separately.
3. For an interrupted worker, stop only the affected account's agents through launchctl bootout. Preserve Remote, both trees and interrupted-job. Reconcile the saved digest with the actual app and previous slot. Restore the verified good tree with its original release.pub and executable verifier. Never requeue the stale job. Archive the marker outside Remote, restore supervisor from reviewed code and fix the Python path. Load only the reconciled agents. If plists are missing follow [worker setup](README.md#trusted-safari-preview-macos-login-service) and reprovision updates. Do not rely on the existing updates-rc command to refresh an already installed supervisor.
4. Confirm local chat, model, data, temporary defaults and denied cross-account access. Recreate Tailscale Serve privately and pair anew. Give no update grant until health and rollback are tested. For the first 0.7.1 swap use the saved manual backup if restart fails.
5. Reinstall the guest from the independently verified kit. Restore reviewed history and configuration while stopped and suspended. Compare every signed or uncertain object with GitHub before proceeding. Reissue compromised App credentials. Archive the previous credential and enroll locally again if phone, origin or custody changed. Rehearse with disposable materials. Clear SUSPENDED at the trusted console only after owner review, then start and verify Test passkey. Review [rotation](AUTHORIZATION.md#audit-and-emergency-recovery) before resuming release privileges. Any uncertainty means stay suspended.

## Saved conversations

Use the existing account backup and restore commands above with a fresh destination on encrypted, owner-enforcing storage. Stop writes, finish generation, quit the desktop and prevent new worker activity. The snapshot is consistent **per database**. It does not freeze all account files at one instant.

1. Compare the externally recorded inventory digest before restore. Format 2 lists the schema of each present Personal and Work database under `history` and file hashes under `files`. Missing scopes may never have been used. Investigate any unexpected absence. Format 1 archives predate this support and cannot recover history.
2. SQLite online backup includes committed WAL data. The kit compares declared user_version (1 or 2) against the complete application schema, including constraints, indexes and the optional 7E preference extension on version 2. It checks integrity and foreign keys before compaction. Both backup and restore run the reviewed reader migration against a disposable copy inside the staging tree and validate the result. Restore also checks archived bytes. Allow space for the staged database, migration probe and its pre-migration backup. The originals and archived version stay unchanged.

   Older verified markers alone do not establish migration compatibility. Recheck archives with this kit. An inconsistent declaration, unexpected structure or failed migration blocks publication. Preserve the original files together, avoid editing user_version and recover from a known-good generation. The kit carries its own pinned reader excerpt so recovery can run offline without executing code from an archive or installed worker. Lock files, journals, temporary jobs and earlier migration copies are excluded. A private-key header in saved text can block backup. Never bypass this guard to copy credentials.
3. A failure leaves the requested destination unpublished until verification and same-volume rename. After an interruption leave any hidden .incomplete-* directory isolated on encrypted media, even if it contains a marker. Check space and source health, then rerun from scratch. If the final destination exists, compare its inventory and test a fresh staged restore before trusting it. Never overwrite an existing destination. Discard abandoned staging only after verifying a replacement. After power loss recheck the medium and retain the previous generation.
4. Restore into a fresh inactive staging tree. Keep remote access disabled. In an offline test account open each staged scope with a compatible reader. Verify expected titles, messages and deletion state. Previously deleted content can reappear from backups. Verify source grants independently. Revoke history access before any live recovery.
5. For authorized local recovery, stop the affected account’s clients and agents, preserve the entire existing Conversations directory including sidecars and independently back up healthy scopes. Assemble a fresh owner-only directory (0700) with the reviewed personal.sqlite and work.sqlite files (0600) under the same account's Library/Application Support/Lemma/Remote. Keep healthy scopes current. Never mix old journals, trust records or another account's files. Verify offline before re-pairing.

Rolling code back to 0.8 leaves these files alone. The older worker cannot serve them. Use a compatible desktop to continue locally. An unsupported newer database needs a compatible reader or reviewed migration recovery. Never lower user_version manually. Deleting a chat leaves independent memory, exports, older backups and possible filesystem remnants. No secure erasure is implied.

## 0.11 independent browser credentials

Keep pairing state outside backups. Before a planned rollback to single-browser code, use the current local controller to revoke secondary records, clear all data rights on the primary and let outstanding enrollment codes expire. Refresh and verify the current recovery supervisor before reviewing a planned downgrade. Only the primary update grant should remain. The application rechecks before confirmation and the supervisor rechecks at swap. This guard does not block emergency recovery or establish data compatibility. Revoke all and intentionally re-pair only the original profile if uncertain. Older software cannot see or reliably revoke later slots. After an unexpected rollback, isolate remote access until the current controller has cleared trust and the owner can re-enroll. On clean restore start with empty trust. Review [per-device recovery](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/MULTI-DEVICE.md) including the on-Mac supervisor refresh. An older fallback may require a compatible desktop reader to recover history and advanced memories.

## Memory recovery for 0.10 and 0.11

Before **Enable advanced memory**, stop writers, back up the whole account to an owner-enforcing encrypted volume and stage a restoration. Keep that baseline separately and offline. The allowlist already includes both scoped JSON files. This kit additionally checks owner-only modes, size, duplicate keys, schema, metadata, scope and record structure before issuing a completion marker or accepting a restore. Older archives with invalid memory content now fail validation. Preserve originals and investigate in an isolated copy. Do not bypass validation.

Conversation databases retain their independent WAL-aware backups. Memory is a bounded single-file snapshot per scope with atomic replacement. Suggestions depend on completed database records, not a separate queue. Keep writers idle because the per-file snapshots do not share a cross-file transaction. Restore matching histories and memory files together. Keep remote permissions disabled until historical prompts, old suggestions, grants and subsequent deletions have been reviewed.

For 0.11 staged data use the matching trusted 0.11 reader first. An older 0.10 build can reject larger stores or misclassify tentative records. Verify Personal and Work independently. Review old inferences and dates. Before a planned rollback use Return to legacy format for each upgraded scope, resolving inactive or expiring records explicitly first. Legacy conversion discards advanced metadata and suppression preferences and can broaden retrieval. Verify a 0.9.1 reader against the staged conversion. An unexpected web rollback leaves upgraded files intact and older readers reject them. Use a compatible build to regain access. Never overwrite current files with an older snapshot merely to downgrade code.

The 8A.1 validator accepts up to 500 entries and 65,536 UTF-8 text bytes per advanced scope, including archived and expired entries. The original 50 entry and 4,096 byte limits still apply to legacy data and explicit conversions. Resolve excess manually on a verified copy. Never edit the version or truncate files.

For older inconsistent Inference entries, backup and restoration force verification to inferred in the new copy only. The original archive digest still has to match. Repaired bytes can therefore differ from an old archive. Review each with the corrected Mac client, leave unverified entries restricted and use Confirm as fact only after checking original wording. Verify both scopes and a browser without inferred access before restoring ordinary remote use.
