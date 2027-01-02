# Phase 8B.5 · private Serve heartbeat repair

**Draft. Do not install from a branch.** This card supersedes the previous installation sequence. Keep the published v0.7.3 object `6b435405ddeb88572514306504817c33e86d6794` and all original commits intact. RC1 has the same defect and must stay unreleased.

| Draft | Reviewed input | Replacement commit |
|---|---|---|
| #21 v0.7.4 | #2 08a682e4c47ed8fd055b5981cba7bf962bd803c6 | `713a2c494adcacc0f56c7f6cf6cfa86c4245bb61` |
| #22 v0.11.0-rc.2 | #16 b659840317200d9de28ffd769dde7c391c091795 | `123c4857cac8ae6dafd3e69d8da46d415e388543` |

### Failure and limits

A healthy listener updates ready even when its proxy is absent from the top-level Web map. Tailscale [1.106.7 ServeConfig](https://github.com/tailscale/tailscale/blob/v1.106.7/ipn/serve.go) supports separate foreground configurations. Both hotfixes validate exactly one complete HTTPS route in its own scope after login, origin and node checks. Only the two known account ports on this node with separate loopback destinations can coexist. Other services, extra handlers, conflicting ports, malformed fields or active Funnel fail closed. A sole trailing proxy slash is accepted. Never clear unrelated Serve settings to force a pass. No new shared module can be required by the fixed 0.7.1 packager, so the journey checks identical validator source in both commits.

The worker still checks after two seconds then every 20 seconds. Recovery still requires a matching version and process start, a heartbeat under 40 seconds old, and unchanged permissions. Never write, touch or copy a health file. A missing heartbeat must stop the update.

### Codex Studio · pre-approval, read only

Use a trusted full public clone with all three draft heads, detached at the independently reviewed operations SHA. No signing material, installed code edits, pairing files, launchd changes, Tailscale configuration writes or live update requests. Run as the first logged-in macOS user while the known-good private URL is responding. The published 0.7.3 worker keeps running.

```zsh
(
  set -eu -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  [[ -z "$(git status --porcelain)" ]] || exit 1
  git diff --name-only 08a682e4c47ed8fd055b5981cba7bf962bd803c6 713a2c494adcacc0f56c7f6cf6cfa86c4245bb61
  git diff --name-only b659840317200d9de28ffd769dde7c391c091795 123c4857cac8ae6dafd3e69d8da46d415e388543
  python3 -IB deployment/check_serve.py
)
```

Each diff must contain only remote_service.py, test_serve_health.py, release-manifest.txt and macOS/Info.plist. The probe extracts both exact trees in separate temporary homes. It observes the existing user agent PID and its unique IPv4 loopback listener via launchctl list and lsof, queries status and serve status only, and exercises each real heartbeat function three times at 20-second intervals. It checks a wrong port is rejected. The baseline is the current local Tailscale identity, not a read of production pairing records. Scratch observations are removed on exit. Require six passes, exit 0 and uninterrupted private chat. Report only SHAs, counts, CLI version and pass/fail. No raw status output. On failure stop and report sanitized field shapes only.

For a separate disposable Mac dress rehearsal use a fresh temporary HOME, Xcode CLI tools, Python 3.12 and Node 22+. No production paths or services.

```zsh
(
  set -eu
  unset SSH_AUTH_SOCK LEMMA_RELEASE_KEY LOCAL_INTELLIGENCE_LIVE
  export HOME=$(mktemp -d)
  python3 -IB deployment/rehearse.py --direct
)
```

This reproduces ready without health from historical packaging, tests exact signed staging, wrong object, pending job, digest mismatch, atomic repair, rollback and return. The worker loop runs autonomously through a 42-second hold and long builds. CLI replies, listener and launchd are simulated. The historical journey separately exercises 0.7.1 → 0.7.4. Linux substitutes the Swift verifier build. No rehearsal proves production success.

### Owner gates · future actions only

1. Review these exact commits, protected branch coverage and current hosted CI. Before signing, the owner must promote the exact reviewed SHA to a covered non-scratch release branch under existing controls, verify effective rules and compare the object again. Never authorize a moving codex/* head. Independently pin this kit too. Run `node governance/verify.mjs --live` with both PRs open against the unchanged dev/instances base. It checks push evidence and eligibility, not branch protection or consent. No new build hashes. Use the reviewed candidate-only proposal, never activate historical policy patches.
2. Confirm initial delivery rights cover these versions. Run `python3 -B governance/notices.py "$(mktemp -d)/notices"` using a recorded scratch path and accompany each delivery with LICENSE, THIRD_PARTY_NOTICES.md and SCOPE.txt. The unsigned review ZIPs are never installation inputs.
3. Follow [supervised signing and independent readback](SIGNING-READINESS.md) for **0.7.4 only**. Require explicit separate publication and local repair approval. Use an independently confirmed tag object ID and public fingerprint. Do not depend on 0.7.3's ordinary updater. Do not run remote_service install, revoke, or pair.

### Studio owner only · local code exchange after signed publication

Use a trusted, clean operations checkout in the first user's existing GUI session. No sudo. Require a verified backup, idle chat, no pending/interrupted update or competing operator, and the expected agent and unchanged pin. Stop on any error. The existing interpreter must be the previously accepted one. Keep this shell for all steps.

```zsh
umask 077
remote="$HOME/Library/Application Support/Lemma/Remote"
agent="$HOME/Library/LaunchAgents/local.intelligence.remote.plist"
domain="gui/$(id -u)"
python=$(/usr/libexec/PlistBuddy -c 'Print :ProgramArguments:0' "$agent")
./setup-release-authority.sh --check-pin "$remote/app/release.pub"
```

Compare fingerprint out of band. The following authenticates the exact published tag, commit, message, manifest and build before checkout and runs the normal Swift build, tests, packaging and worker self-test. It does not stop the worker. Preserve both printed code digests privately for activation and rollback.

```zsh
read -r "oid?Independently approved 0.7.4 tag object ID: "
"$python" -IB governance/repair.py stage "$oid"
```

Only after separate owner authorization, enter those digests. Stop only the web worker. Wait for a clean exit. If launchctl cannot establish absence, the ready marker remains or a digest changes, halt. Do not remove markers. The helper requires the GUI domain and launchctl service-not-found status 113. Verify that status convention locally with an absent fictional service before taking the worker offline.

```zsh
read -r "old?Original digest: "
read -r "new?Staged digest: "
launchctl bootout "$domain/local.intelligence.remote"
```

```zsh
"$python" -IB governance/repair.py activate "$old" "$new" &&
since=$(date +%s) &&
launchctl bootstrap "$domain" "$agent" &&
"$python" -IB governance/repair.py check "$since"
```

The exchange swaps only Remote/app with Remote/repair-074/app under the update lock. Keep both directories. No registration, private artwork, trust, agent plist, plugin, account storage or network changes. Require three advancing fresh heartbeats from the same newly started worker matching the ready PID and launchd, then check private HTTPS, original iPhone pairing, ordinary temporary chat and unchanged permissions. Keep the other account untouched.

**Failure or interruption** — No automatic local rescue is assumed. Inspect the two VERSION markers and digests before doing anything. If the original app remains live and the job is unloaded, simply bootstrap the original plist. If 0.7.4 is live but unhealthy, stop that job if loaded and wait for clean exit. With owner consent restore the original verified directory using the recorded digests in the same order.

```zsh
"$python" -IB governance/repair.py restore "$old" "$new" &&
launchctl bootstrap "$domain" "$agent"
```

Expect chat and pairing on 0.7.3 with the known heartbeat limitation. On uncertainty, stale files, changed digests or ambiguous versions stop for local review. No forced exchange, state rewind or repeated installation. This repair is not a downgrade path from RC2.

### Return to the phone workflow

Verify the existing independent supervisor, its interpreter and installed code. The supervisor and updater bytes did not change from #2. If absent, provision with the installed 0.7.4 worker's `updates-rc` only after confirming the sole intended browser and explicit permission. Do not reset an existing grant. Confirm recovery loaded and compare both files.

```zsh
launchctl print "$domain/local.intelligence.remote.recovery" >/dev/null &&
cmp "$remote/app/web_release.py" "$remote/Recovery/web_release.py" &&
cmp "$remote/app/scripts/updater.py" "$remote/Recovery/scripts/updater.py"
```

Only then independently approve, sign, publish and read back #22. Confirm RC2 on the authorized phone, allow the supervised health window and rollback, and verify version, pairing and previous 0.7.4 slot. Keep the single-browser boundary through acceptance. Separately authorize the native build from #22 (0.11.0 build 16) and local recovery refresh before additional devices. Preserve the frozen [downgrade safeguards](https://github.com/iandorsey00/lemma/blob/123c4857cac8ae6dafd3e69d8da46d415e388543/RECOVERY.md#rollback).
