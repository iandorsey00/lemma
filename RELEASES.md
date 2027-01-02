# Web release operations

See the [consolidated release plan](RELEASE-PLAN.md) for current order. Earlier version sections describe historical compatibility cases. Intermediate tags are rehearsal fixtures.

## Trust and scope

The Mac builds from one configured GitHub repository over HTTPS. The paired phone controls the current account's web UI and Python worker. Schema 1 has no data migration. The updater never changes account preferences, models, libraries, pairing, native applications or Tailscale configuration. An approved release is executable code running as the account owner. Review it accordingly. Tests and local builds provide compatibility checks. The pinned Ed25519 key is the release authority.

On 0.7.1, every paired browser can confirm a stable-tag update. The installed code lists tags, chooses the highest stable number, verifies the annotated SSH signature and version, builds and tests, then packages its own fixed list of modules. It renames app into a backup before moving the candidate into place. The running service notices VERSION and exits. Its per-user KeepAlive agent starts the replacement. The old process cannot repair a replacement that fails after launch.

## One-time bootstrap

1. Review the maintenance branch separately from the feature branch. Its 0.7.3 release contains the 0.7.2 desktop baseline and release management. Use a clean test account and test the signed transition first. Keep 0.7.3 the highest stable tag during bootstrap. The legacy client can skip an intermediate tag.
2. The existing trusted key holder must authorize and sign the reviewed stable commit. If the only signer is on the Mac, this requires access to that Mac or an already provisioned trusted signer. Keep a recoverable copy of the current Remote/app and the pinned public key. Plan for local assistance if the first restart fails.
3. Once 0.7.3 is explicitly approved and published, the paired owner can use **Check for updates**, confirm exactly v0.7.3 and reload Safari after restart. This first transition still uses 0.7.1 recovery behavior. Check pairing and chat. A local RC folder has no role in signed discovery.
4. On the owner's Mac account, verify the intended browser is paired. If uncertain, revoke and re-pair first. Run the following once from the installed, verified bootstrap. This grants the paired browser permission to manage stable and RC updates. The channel starts on Stable.

```zsh
python3 -IB "$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py" updates-rc
```

This provisions an owner-only Recovery copy and a per-user launchd agent watching Remote/jobs. It starts on demand and has no listener. An ordinary pairing receives no administration grant. Use updates-stable to allow stable only, updates-dev to explicitly include development, or updates-off to withdraw authority. Pairing replacement, expiry and revocation also remove access. Reauthorize locally for a new browser. Keep the second account on its own settings. Enable updates there separately only when desired.

## Routine iPhone flow

Open **Software updates** (软件更新) in paired Safari. Choose an authorized channel and confirm. Stable accepts vX.Y.Z, Release candidate adds -rc.N, Development also accepts -dev.N. Higher numeric versions win. Within a version, development precedes RC and stable follows both. Switching back to Stable filters future offers and never silently downgrades.

Check for updates. The tag list is discovery only. Review verified notes, UTC tag date, short commit, component scope and backup. Confirm installation within three minutes, or cancel. Keep the Mac signed in, awake, online with Tailscale Serve, Python 3.10+, Git, OpenSSH, Xcode command line tools and at least 2 GiB free. Allow several minutes. The browser may disconnect. Reopen Software updates to resume monitoring. After a successful restart the page reloads and clears transient chat and draft text. Verify the running version and recent health time, then ask a fictional test question. Repeat the check after approval of the final stable tag.

Each command signs a fresh challenge, origin, route and exact body using the paired browser key. The permission has its own revision and channel ceiling. The offer is single-use and binds generation, current version, full commit, web target, operation and approved tag or backup digest. The supervisor re-fetches the exact tag and rechecks the permission under the registry lock before exchange. An unlocked authorized browser can confirm updates. Face ID or separate passkey step-up is a future enhancement.

## Preparing, authorizing and publishing

### Owner review before any use of a signing credential

1. Keep the maintenance bridge and application as two separate open, same-repository PRs against `dev/instances`. Compare the current base and full head SHA with the independently reviewed values. Both exact **push** jobs from `.github/workflows/check.yml` must pass. A successful synthetic PR merge job alone is insufficient. Freeze on any changed commit, rerun, base, manifest or build digest until reviewed again.
2. Compare the manifest, module list, plist and changes in a clean development clone. The app's manual workflow takes the commit only and produces unsigned hashes. The separate operations workflow also takes a PR number. Manual dispatch requires the corresponding workflow on the default branch. The isolated authority can reconstruct its own proposal directly. No CI artifact grants authority.
3. Use the existing independently verified **public** Ed25519 pin. Compare the fingerprint against an offline record for the intended account. A matching key name, GitHub badge, Apple ad hoc signature or passkey is insufficient. The browser's P-256 credential is unrelated. Stop if the approved signer cannot use the matching private key. Never generate a replacement, copy private material into a checkout or substitute the key from a candidate.

Read-only checks in a clean clone with the intended application head checked out and a current origin tracking ref follow. Run the public fingerprint check separately on the intended Mac.

```zsh
(
  set -eu
  git rev-parse HEAD origin/dev/instances
  git merge-base --is-ancestor origin/dev/instances HEAD
  git diff --stat origin/dev/instances HEAD
  git show HEAD:release-manifest.txt
  for file in release-manifest.txt web_modules.txt macOS/Info.plist scripts/build-mac.zsh; do
    git show "HEAD:$file" | shasum -a 256
  done
  git ls-remote --tags --refs origin refs/tags/v0.7.3 refs/tags/v0.11.0-rc.1
)
```

```zsh
ssh-keygen -lf "$HOME/Library/Application Support/Lemma/Remote/app/release.pub"
```

An existing intended tag requires reconciliation with the audit record. Never delete, force or recreate it. A previously approved bridge tag is expected by the time the RC is reviewed. Check the entire tag list for higher stable versions before the legacy update.

### Independent authorization

Use the owner-controlled isolated signer and [operations guide](https://github.com/iandorsey00/lemma/blob/fix/rc1-recovery/AUTHORIZATION.md) at the reviewed kit SHA. Practice first, including rejection. The production **Sign and publish** action authorizes both operations together. Do not use it with permission only to prepare or only to sign. Check the private HTTPS origin, exact proposal digest, repository, PR, SHA, version, channel, CI, scope, rollback and bilingual notes before confirming with the enrolled passkey. Reconcile interruptions against the stored object and remote ref before retrying.

The only maintenance target here is stable `v0.7.3` on #2. Review `v0.11.0-rc.1` separately with channel `rc`, plist base `0.11.0`, schema 1 and components web and worker. The native updater only discovers stable tags. Never derive the RC tag from the plist or tag a branch name. Stable promotion needs a new manifest, commit, checks and approval. The candidate build hash requires separate policy review. See [approval order](RELEASE-PLAN.md).

If the independent service is unavailable, defer publication. An explicitly approved offline bridge procedure would need a trusted isolated device, the same pin, independent review of the immutable object and separate publication approval. A raw Git signing command bypasses the dashboard checks. Do not substitute one for authorization.

### After an authorized publication

Check a fresh fetch of the exact tag ref against the approved annotated **tag object ID**, its embedded tag name, direct commit target and independent pin. The worker verifies an SSH signature in namespace `git`, principal `lemma`. A lightweight tag or signed commit alone cannot pass. Keep the tag object ID distinct from the commit SHA and the manifest SHA-256. Record all three. Require a fresh eligible browser offer and separate installation confirmation. Never distribute credentials with builds.

Keep a protected offline recovery copy of the signing material. A new key requires independently authenticated local pin replacement on each account and a tested recovery backup. Signed packages preserve the installed pin. If a key is compromised, revoke update access, suspend publication and restore verified code and a trusted pin locally before re-enabling.

## Recovery and verification

The supervisor lives outside app and the queue survives browser and worker restarts. It builds in a private temporary directory, verifies the candidate again, compiles the browser verifier, runs unit tests and self-test, and exchanges directories atomically on macOS. The previous tree stays in previous-*/app. A fresh worker must report the expected version after startup, validate the Tailscale identity and see its loopback proxy in Serve status within 120 seconds. Failure exchanges the previous directory back, restarts only the web LaunchAgent and checks health again. A network outage may leave the previous code restored with an unconfirmed health status. The heartbeat checks local service readiness. Confirm end-to-end reachability from the phone.

Complete [downgrade preparation](RECOVERY.md#rollback) first. For intentional rollback use **Review rollback**, verify the local backup digest and version and confirm. Only the recorded previous copy eligible for this channel is offered. Keep recovery files private. A stale or failed check can be retried. For a stalled queue check login session, disk space, Login Items, Python path, Tailscale and the two per-user agents. The recovery copy is deliberately independent. Review and refresh it locally when changing its protocol or interpreter. Avoid a simultaneous legacy Mac web update during deployment.

If local recovery is necessary, disable update permission, unload the account's recovery and remote LaunchAgents, preserve the failed tree and job record, restore the verified previous app directory with its original pin and reload the agents after reconciling the interrupted job. Preserve trust.json and the rest of Remote. A cold FileVault boot still requires an authorized login. Avoid remote deployment during unresolved power or login issues.

Run `LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh`. The historical tests run real signature verification, package self-tests and swaps using fictional keys and simulated transport, Swift builds and health. Where Playwright and WebKit are already provisioned run `python3 scripts/check_software.py`. Before approval test actual iPhone Safari in both languages, backgrounding during installation, proxy loss, denied access from the other account, revocation, failure to boot and recovery under launchd on an isolated Mac.

## Native app boundary

The desktop version is read from the current user's Applications/Lemma.app when available. Native updates remain locally confirmed. A later phase needs an authenticated app handoff, idle-state and unsaved-work checks, deferral until safe quit, signature and identity validation, relaunch readiness and independent app rollback. Require explicit version compatibility and reversible migration plans before coordinated installs. Never force-quit a working desktop session for a web update.

### Unconfirmed recovery

Software updates shows the pairing deadline, worker heartbeat, local model inventory, loaded supervisor and disk warnings to the update administrator. Model presence does not prove inference works. If rollback cannot be confirmed, the supervisor moves the job out of the launchd queue to Remote/interrupted-job and blocks further changes. Stop both agents locally, save that record and both trees, verify the known-good digest and restore the trusted version. Archive the marker outside Remote only after reconciling state and confirming health. Never requeue the file. Check pairing before extended travel. A pairing lasts 180 days.

## Conversation continuity release gates

Keep 0.7.1 → 0.7.3 → 0.8.0-rc.1 → 0.8.0 ahead of the proposed 0.9.0-rc.1. Use the reviewed manifest-aware packager. A direct 0.7.1 package omits history.py and cannot provide continuity. Keep the bootstrap independently deployable. The worker manifest remains version 1 and covers web and worker only. Install the 0.9 native app separately to manage grants and share history.

An older desktop or worker ignores the new files. Only upgraded clients can open them. A web rollback leaves history in place and suspends web continuity on pre-history builds. The supervisor restores code only. SQLite user_version 2 is separate from release metadata. Newer unknown history formats refuse access. Before any incompatible migration require an explicit compatibility plan for **both** readers and the rollback build, including [offline recovery](HISTORY-RECOVERY.md). Never auto-restore an older database on code rollback.

This stacked draft is ineligible for production signing. Reconcile the application branch against dev/instances after its prerequisites land. Require exact-commit Linux and macOS checks and independent release review. The signer policy in the separate authorization work pins scripts/build-mac.zsh. Review its addition of history.py to the native bundle and independently verify the resulting SHA-256 before authorizing that policy change. Retain earlier approved pins for earlier releases. Never trust a hash solely because it appears here.

```sh
shasum -a 256 scripts/build-mac.zsh
```

Draft build script digest is `6cb58159ae330ed46053d4e5dc33693224e79ec63acdff9350f25b861543adc8`. Recheck after integration. Extend the deployment backup kit separately before relying on it for conversation data.

## 0.9.1-rc.1 model controls

Follow the 0.9.0 release line. Recheck exact ancestry, push evidence, deployment rehearsal and independent signer approval before any release. The native build script, worker module allowlist, signed release manifest format and verification policy are unchanged from #5. The pending build pin decision in #6 still applies. This branch adds no signer exception.

The first new reader adds a defaulted chats.preference column within history format 2 after backing up existing stores. Earlier readers query named columns and leave the extension intact. They ignore the override and retain their previous selection behavior. Install both components separately to synchronize modes. Code rollback never restores an older conversation database. Verify both scopes with the [recovery kit](https://github.com/iandorsey00/lemma/pull/7). Its historical journey currently targets 0.9.0-rc.1. Refresh the pinned release rehearsal independently for the final 0.9.1 proposal. The optional models.json owner configuration and device defaults are separate from the account snapshot allowlist.

## 0.10.0-rc.1 · Optional memory format 2

Keep this draft behind the 0.9.1 release. Web and worker only. The release manifest stays at schema 1 and conversation SQLite stays at 2. The pinned native build script is unchanged. Install matching desktop code separately. No automatic memory conversion occurs. Require a verified encrypted snapshot before local activation. Keep advanced memory off during mixed-version rollout. Older code rejects upgraded memory files. Follow the [downgrade procedure](MEMORY.md#boundaries-and-recovery) before reverting either reader. Code recovery never replaces account data. Rehearse with the matching recovery draft before authorization. No signing policy is activated here.

## 0.11.0-rc.1 · Consolidated candidate

Use the [deployment guide](DEPLOYMENT.md). The shorter path requires the maintenance bridge and independent local recovery provisioning. The original supervisor packages both languages with embedded licensing. The refreshed packager also copies standalone notices. The native build has a new digest requiring independent review. No production policy is activated here. Keep advanced memory off while either reader is old and plan for [rollback](RECOVERY.md) before adding devices.
