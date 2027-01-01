# Owner rollout

Plan roughly 2–4 hours for review, backups, rehearsal and a first supervised install once prerequisites exist. Allow a separate half day for first-time VM, signer, credentials and access policy work, plus several days of everyday testing. Keep local assistance available. Nothing here authorizes a production operation.

1. Complete [release gates](RELEASE-PLAN.md) and [independent verification](RELEASE-CHECKLIST.md). Use the reviewed [operations branch](https://github.com/iandorsey00/lemma/tree/feature/candidate-rehearsal) for VM setup, provisioning, travel and backup guides, pinned to its reviewed SHA. It stays outside the app. Keep signing isolated with its own private HTTPS origin, no shared directories, no public listener, owner-only passkey and offline recovery.
2. On the first account verify actual desktop and worker versions, installed pin fingerprint, Mac login agent, Tailscale origin and pairing. Stop if the assumed 0.7.2 desktop or 0.7.1 worker differs until the path is reviewed. Secure a verified [external backup](RECOVERY.md). Preserve the old app and worker separately.
3. After bridge publication use [one-time bootstrap](RELEASES.md#one-time-bootstrap) in the original paired browser. Confirm exactly 0.7.3. Verify login restart, paired chat and pin. Perform the local updates-rc step there to install recovery. Confirm launchd loaded the independent agent and test recovery in a disposable account. Leave the second account alone.
4. Only after independent candidate authorization and publication choose Release Candidate on the approved browser. Check the exact version, commit and signature, confirm installation, wait for restart and verify health, rollback slot, existing browser and default temporary behavior. A healthy worker alone does not update the native application.
5. Save work and quit the desktop normally. Build the same verified checkout with the existing trusted **public** key and install separately in the account's Applications folder. Keep the previous app offline. Replace the placeholder with the verified public key path. Check both About notices, Dock icons, English and Chinese and Work isolation.

```zsh
LEMMA_RELEASE_KEY="/path/to/verified-public-key.pub" zsh scripts/build-mac.zsh
codesign --verify --strict .build/Lemma.app
open .build/Lemma.app
```

6. Follow [device setup](MULTI-DEVICE.md), including the explicit local recovery refresh, before granting another device software access. Connect the MacBook browser privately to the same account's Serve origin. Check intended access and denial from other devices. Verify certificate renewal, node expiry, sleep, cold boot and FileVault sign-in. Keep remote Work disabled.
7. Leave advanced memory inactive until both readers are current, backups are tested and a compatible recovery reader is available. Repeat smoke checks after login and network changes. Record only result, version and elapsed time. Stop on an unexpected grant, stale pairing, failed recovery, storage warning, undue pressure or phase mismatch. Follow [rollback](RECOVERY.md). Defer all second-account changes to separate acceptance.
