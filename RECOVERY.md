# Recovery quick guide

**Stop updating on uncertainty.** Disconnect affected clients. Keep the last known good application, pin and account data. Check Software Updates for running version, progress, health and previous version. Avoid repeated installs. If compromise is suspected, isolate the host, revoke device access locally and suspend the independent signer before restoring trust.

## Before change

Use the [separate recovery kit](https://github.com/iandorsey00/lemma/blob/fix/rc1-recovery/RECOVERY.md) at a verified revision. Quit after saving, stop writers and confirm no update is pending. Mount encrypted external storage with ownership enabled. Use fresh absolute paths **outside the account**, never reuse a destination. The tool writes plaintext within the mounted volume.

```zsh
./setup-release-authority.sh --backup account "/Volumes/ENCRYPTED/account-A"
shasum -a 256 "/Volumes/ENCRYPTED/account-A/inventory"
./setup-release-authority.sh --restore account "/Volumes/ENCRYPTED/account-A" "/Volumes/ENCRYPTED/verify-A"
```

Authenticate the inventory digest independently. Check Personal and Work conversations and scoped memory in the offline staging area. Keep two generations plus the pre-upgrade baseline. Eject the volume. Preserve verified installer copies separately. Exclude pairing state, secrets and private signing keys. Use separate offline custody for authority recovery. Never run the snapshot against another user's files.

## Rollback

- **First bridge failure** requires local help. The original 0.7.1 worker lacks independent recovery. With the job stopped, restore the verified previous Remote/app directory, check ownership and pin and start the original user agent as described in [release operations](RELEASES.md). Avoid replacing the enclosing account directory.
- **After provisioning**, let the supervisor complete its bounded health check and rollback. Verify actual running version and chat before another attempt. If the agent, disk or previous slot is unavailable, keep the worker isolated and restore verified code locally. A restored worker does not restore native software, change the signing authority or rewind account data.
- **Planned downgrade** requires a fresh backup, compatible readers and [device cleanup](MULTI-DEVICE.md). Revoke extra slots and outstanding invitations before a single-browser worker. If needed revoke all and re-pair only the primary, then grant administration locally. Use Software Updates → restore only for the verified previous slot with separate confirmation. Quit and restore the earlier desktop separately. After unexpected rollback, keep access isolated until a compatible controller has removed unrecognized credentials.
- A 0.7.3 fallback cannot read saved conversations or advanced memory. Keep databases intact. Use a compatible reader to regain access. For each upgraded scope follow [memory recovery](MEMORY.md#boundaries-and-recovery) before reverting readers. Legacy export is limited to 50 records and 4,096 UTF-8 bytes, loses metadata and can expose more data. Advanced limits are 500 and 65,536 including inactive entries. Never truncate or change version markers. Reject unsupported formats, mismatched structures or corrupt copies. Recover matching histories and memory together, verify restored inferences and recheck prior deletions before reauthorizing any browser.

### Single-browser boundary

The candidate blocks a planned web restore from 0.11 to an earlier series until the current recovery script has been [refreshed and compared](MULTI-DEVICE.md), the original primary is the sole stored device, all its source, memory and history permissions are off, and no live invitation remains. Keep only its required update permission. Revoke peers individually and allow unused codes to expire. An expired peer can be invisible to the device picker. If the original slot is gone or stale records remain, use **Revoke all** on the current controller, pair the intended primary only and reauthorize updates locally. Expect loss of all previous grants. Verify backups and handle both memory scopes separately. These device checks cannot assess user data compatibility.

Review, confirmation and the supervisor's final locked exchange check the registry independently. A changed state invalidates the restore. Automatic health recovery stays available even if user cleanup is impossible. After unexpected rollback, isolate access first. An old revoke command cannot remove unknown slots. With writers stopped, use a verified current local management copy to revoke all, confirm the registry has no primary, extra devices or invitations, then authorize fresh access only after reader and supervisor checks. Old controller versions may refuse to manage a downgraded worker. Keep the trusted current tools offline for this case.
