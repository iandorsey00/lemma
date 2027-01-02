> **Phase 8B.5** — Follow [the heartbeat hotfix card](HEARTBEAT.md). Older release and installation steps below are historical only.

# Phase 8B.4 supervised gates

**Hold publication.** Keep the application frozen. Use the existing Studio administrator and independent MacBook for encrypted backup and future supervised owner signing. No new administrator, VM, signing service, remote signing or publisher App. Nothing here grants permission to change GitHub, approve a digest, sign, publish or install.

| Input | Reviewed Git commit | Use |
|---|---|---|
| dev/instances | `46e0ba9a9db69f05a6e69171bc03fe50a3e8402c` | Fixed base for both proposals |
| #2 | `08a682e4c47ed8fd055b5981cba7bf962bd803c6` | v0.7.3 stable bridge |
| #16 | `b659840317200d9de28ffd769dde7c391c091795` | v0.11.0-rc.1, first account only |
| #17 | `5dcdfa7f57d7302137ab55deebce35ad82216305` | Administrative source, never an application tag |
| #18 | `4671d0f4073d0e94caa933e1b9f1140e1d450ed7` | Frozen governance baseline |
| #19 | `b845916318209c4192779ed8c48a17d06e204ef4` | Accepted recovery and supervised signing baseline |

Physical Safari, device isolation and disposable LaunchAgent recovery were accepted independently for the frozen baseline. This review rechecked Git objects and push evidence. Neither establishes production signing readiness.

## Separate decisions

1. Use the [frozen distribution plan](LICENSE-REVIEW.md). Confirm direct rights for notice-free delivery and downstream notice packaging before public tagging. Hold any channel with unmet third-party obligations. Keep the rights record private.
2. Prove [GitHub protections](REPOSITORY-PROTECTION.md) and [supervised signer readiness](SIGNING-READINESS.md) before enabling publication. Keep the owner in control of merges and credentials. Review the [candidate-only digest](BUILD-POLICY-REVIEW.md) independently. A governance PR or rehearsal grants no release authority.
3. The [independent restore](HOUSEHOLD-BACKUP.md) passed. Keep the verified copy available and check for subsequent changes. Review historic custody and compare both installed public fingerprints independently. Never combine backup access with a live signing session. Use separate owner decisions for signing, publishing and installation for each tag. Verify the exact public tag from Studio before installation.
4. Use the [first-install checklist](#first-install-checklist). Keep both PRs open and the base fixed through read-back and reconciliation. Follow [PR disposition](PR-DISPOSITION.md) only after authorization.

## First install checklist

Future local operator actions only. No authority is granted by a successful rehearsal.

1. Confirm first account, desktop 0.7.2 and worker 0.7.1, current verified backup, matching pin, existing pairing, launchd and private Tailscale route. Keep a local operator present. Preserve the original worker and desktop. No live signing key in this account during an update.
2. Before public tagging, obtain the pending initial-delivery authorization, resolve third-party duties and generate the [notice packet](LICENSE-REVIEW.md). Deliver LICENSE, THIRD_PARTY_NOTICES.md and SCOPE.txt together with the approved distribution. Retain them in a private persistent folder outside app and rollback slots and compare both hashes after each hop. If direct delivery is not authorized, hold public tags. Do not present the unsigned review wrapper as signed.
3. Only after verified publication of #2, use the original paired iPhone to check and explicitly confirm **v0.7.3**. It must be the highest stable version. Confirm login restart, web version, unchanged pin, temporary chat and pairing. The first swap has no independent supervisor. If unhealthy stop, preserve both trees and restore the verified old code locally under supervision. Never overwrite current data or replay trust.
4. Confirm the single intended browser before this separately authorized Studio step. The bridge command installs the recovery agent and grants that browser an RC ceiling. Its selected channel remains Stable.

```zsh
worker="$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py"
python3 -IB governance/runtime_check.py &&
python3 -IB "$worker" updates-rc &&
launchctl print "gui/$(id -u)/local.intelligence.remote.recovery" >/dev/null &&
recoveryPython=$(/usr/libexec/PlistBuddy -c 'Print :ProgramArguments:0' "$HOME/Library/LaunchAgents/local.intelligence.remote.recovery.plist") &&
"$recoveryPython" -IB governance/runtime_check.py
```

If provisioning or the probe fails, stop. Revoke the grant locally with `python3 -IB "$worker" updates-off` on the bridge and resolve the actual interpreter before continuing.

5. Verify recovery readiness and rollback backups, then complete the independent #16 decisions. In Software Updates choose Release Candidate. Confirm **v0.11.0-rc.1**, expected commit and signature. Wait for reconnect and verify version, heartbeat, recovery, previous slot, unchanged grants, temporary defaults and embedded notices in both languages. On uncertainty check status before retry. Allow supervisor recovery. Reconcile any interrupted job before further updates. Do not restore old grants. For intentional downgrade review [the frozen application's compatibility checks](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/RECOVERY.md#rollback) first.
6. The worker does not update the native app. Keep the existing desktop until separate authorization for a matching controller. Before additional update devices, refresh recovery locally via the verified candidate's `refresh-recovery` command after controller and backup acceptance. Do not enable advanced memory with incompatible readers. Leave the other account untouched and Stable. Keep 0.7.3 highest stable until all legacy workers have bridged or have a separately trusted recovery plan.
