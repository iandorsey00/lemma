# Independent paired browsers · 0.11 candidate

Only the installed private Personal worker supports this. The one-session foreground demo remains separate. Keep both the Mac application and worker current before adding a second browser. Each macOS account owns its registry, pairing codes, grants, histories and recovery jobs. A device here means a browser profile with a nonexportable signing key. Two profiles on one computer can be separate devices. A copied or shared key cannot identify different hardware.

## Owner workflow

1. On the server Mac, open Personal → Remote access. Enter a short distinct label and choose **Create code**. Keep the code private. Each new code cancels the last unused code. It expires after five minutes or five attempts. Up to eight active pairings are allowed.
2. On that device, use the private Tailscale Serve HTTPS origin. Enter the ten digits there. Refresh on the Mac and verify the label and last activity before enabling any access. New devices get temporary Personal chat only. Repeat from the Mac for each separate browser. Safari and Home Screen can have distinct storage. If an existing session resumes, verify the label in Settings. A separate pairing never displaces a valid key.
3. Use the device picker to inspect absolute expiry (180 days), recent successful signed requests (minute precision, including automated refreshes) and the independent permission switches. Activity does not renew expiry. Rename locally. Require separate grants for history, memory review, inferred context, document sources and software management. All authorized document readers in one account see the same approved copies. Editing a library invalidates affected sessions' stale grants.
4. Enable software administration only on the intended device after verifying the recovery service. The local choice sets a ceiling and initially selects Stable. Channel preference and offers belong to that device. Installation changes the worker for the whole macOS account. A device with update privileges may use its own channel even if another device selected a different one. Never give administrative rights to a shared browser.
5. Revoke the selected browser on the Mac, or use Forget browser on that device. Revoke all also cancels outstanding invitations. On loss, remove the device from Tailscale too. Expired credentials cannot read data or install. Generate a new code and explicitly regrant privileges. No remote enrollment, device list or cross-device revocation endpoint is exposed.

## Compatibility and resource limits

The legacy browser slot retains its key, expiry and permissions. Additional independent slots are keyed by random generation. The worker verifies each request against the active key and origin, fresh nonce, body and route. It checks revisions at commit and delivery. Temporary jobs and offers live separately per generation. Revocation cannot recall previously delivered data. Saved chats are shared within the permitted scope. A writer may intentionally stop a shared conversation. Stale simultaneous writes fail and require refresh. The worker admits at most two temporary generations, with bounded lifetime and cancellation. Saved generation retains the existing per-scope lock. Other accounts share Ollama scheduling only. Under pressure wait for completion before switching models.

The bootstrap supervisor understands only the original slot. After the signed candidate is running, refresh it **locally** before granting another device software rights. From the enrolled macOS account with no update pending, check the installed version, verified source, agent and backups first.

```zsh
cd "$HOME/Library/Application Support/Lemma/Remote/app"
python3 -IB remote_service.py status
python3 -IB remote_service.py refresh-recovery
cmp web_release.py ../Recovery/web_release.py
```

The local operation copies the installed supervisor atomically, requires identical updater tooling and refuses pending jobs. It does not change the agent plist or release key. Verify launchd and a disposable recovery drill separately. A match of files alone cannot establish service health. Older CLI controls for single-browser access and updates refuse ambiguous device selection. Use the new Mac panel.

Before intentional rollback to a single-browser worker, revoke additional devices on the current Mac, cancel outstanding codes and check only the original pairing remains. Older workers ignore additional slots. After an unplanned downgrade use a trusted current management copy or isolate the worker and revoke **all** pairings before returning to multi-device operation. Older revoke commands cannot invalidate unknown slots. Never blindly restore trust from a backup. Revoke restored keys before reconnecting.

## Independent check

Use a disposable account and separate browser profiles. Verify an existing primary browser, new chat-only secondary, independent grants, denial of Work, concurrent temporary jobs, stale edits, expiry, selected revocation and revoke-all. Test an actual Tailscale network switch, macOS login and Home Screen behavior physically. Record only outcomes, never codes, labels, addresses or private content.

```zsh
HOME="$(mktemp -d)" python3 -Bm unittest -v test_devices test_trusted test_history test_memory_privacy
```

### Recovery without replacing a credential

This candidate uses the existing page-based nonexportable P-256 key pair. Enrollment needs secure storage and Web Locks to serialize tabs. It checks for an existing identity under the lock, commits the original record format, then reads back and proves the matching keys before submitting a code. Existing interrupted pending records remain readable. No post-enrollment key promotion is needed. A lost response may mean the Mac already accepted the request. Use **Check this browser** or reopen the same profile before requesting a new code. Check the Mac first if replacing an inactive key. The short status label is local. Never report codes, keys, private URLs or chat contents.

Returning to the foreground rechecks permissions and updates the open list. Hidden or obsolete list responses are discarded. An unavailable chat can require a fresh grant snapshot without a second pairing. For the evidence and controlled retest see [physical verification](RELEASE-CHECKLIST.md#focused-physical-retest-for-the-rc-correction).

Follow [single-browser preparation](RECOVERY.md#single-browser-boundary) before **any** planned return to an earlier series, including the first rollback after a bridge upgrade.
