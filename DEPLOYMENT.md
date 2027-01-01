# Remote release deployment • decision and quick start

**Hold production deployment until the device gates pass.** This kit prepares a private signer and a recoverable worker update. It cannot unlock a cold Mac or renew an expired browser pairing. Arrange trusted local help for an extended absence. Allow 3–5 hours for first setup plus a weekend for power, outage and restore drills. Budget the [existing-equipment estimate](AUTHORIZATION.md#options-and-cost) plus encrypted backup media and any UPS. No new subscription is assumed.

## Before returning to the Mac

- Review [bootstrap #2](https://github.com/iandorsey00/lemma/pull/2), [integrated RC #16](https://github.com/iandorsey00/lemma/pull/16), [authority #3](https://github.com/iandorsey00/lemma/pull/3) and [the rehearsal](REHEARSAL.md). Check current SHA and **push** results on each release. Re-review changed commits. Run the single command below on a disposable full development clone.
- Record the approved deployment-kit commit independently. Review guest code, unit, App permissions, owner phone policy and offline key custody. Get separate authorization before any live change.
- Arrange local fallback, an encrypted removable volume and access to the existing trusted signer. Prepare GitHub MFA recovery and a second way to reach the tailnet admin console. Keep secrets out of Git, issues, CI and Codex.

```zsh
./setup-release-authority.sh --rehearse
```

The [0.11 release plan](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/RELEASE-PLAN.md) supersedes earlier proposed feature-by-feature publications. Keep the stable bridge available to all legacy accounts before publishing a higher stable. Upgrade only the owner first. Do not use the older application sources in this kit for the candidate.

## Integration and defensive review

| Component | Decision and remaining gate |
|---|---|
| #2 → dev/instances | 0.7.3 includes the maintenance baseline, scoped health and independent recovery. Historical fixed-list packaging and SSH verification work offline. The first replacement has only manual recovery. Keep this the highest stable version until every legacy installation intended for upgrade has crossed the bridge. Other paired 0.7.1 clients can see and confirm any stable tag. Publication is repository-wide. |
| #16 → dev/instances | Contains #1 and #2 and keeps 0.7.2 native compatibility. Verify the update grant, select RC on only the first account. Desktop installation and native permission UI are separate. A web update cannot add the new native controls to 0.7.2. |
| #3 → #1 and this kit → #3 | Independently review and extract the signer from the kit. Neither stacked PR is an eligible release target. Never install the signer via a worker update. No dependency on a default-branch dispatch workflow. Manual trusted signing remains possible. |
| #5 → #1 | The long rehearsal tests the historical 0.9 transition. The [policy proposal](policy/README.md) remains inactive. Reconcile the exact release head with dev/instances, refresh the candidate SHA and require both push checks. Review build policy independently on the trusted signer before adoption. |
| Conversation data | Rehearse [restoring both scopes](RECOVERY.md#saved-conversations) per account before enabling history. Use the matching desktop for new controls. Temporary chat stays the default. Browser pairing and source permissions are outside the backup. |
| Authorization order | Only after separate owner approval for each, sign #2 then #16 while each is open, exact reviewed head descends from current dev/instances and both push jobs are green. Do not close by merging first. If the base advances by merge or squash, integrate it, refresh pins if necessary, rerun CI and re-review. Create a new open PR against dev/instances for stable promotion with a new manifest commit, unchanged 0.8.0 plist and stable notes. Rehearsal pins are historical fixtures only. |
| CI integrity | Two build digests are proposed only for rehearsal. Check each gate before deployment. GitHub job names, labels and step name match check.yml. Successful PR merge checks alone are insufficient. Rehearsal CI is additional evidence outside the pinned policy. Review all source and tests, including scripts that tests invoke. A green run cannot establish code safety. |
| Publication | Public rulesets API returned an empty list during review. Private settings, branch protections, actual App permissions and bypass behavior remain unverified. No live write attempted. Require the disposable repository drill in [provisioning](PROVISIONING.md). |
| Isolation | An administrator can inspect the VM. Worker users must lack access to VM disk, console, backups, administrator session, signing copies and network origin. A separate macOS login for UTM is essential. Same-user launchd recovery handles failures but cannot defend against malicious signed code running as that user. |
| Availability | GitHub, tailnet, home network, powered and unlocked host, logged-in users and clock are dependencies. The guest can fail while chat and installation of published tags continue. The guest cannot recover a broken worker. The local supervisor requires no signer. It confirms a recent version and local Serve routing, not external reachability or model response. |

## At the Mac Studio

1. As owner check the installed worker, its trust deadline and the pinned **public** fingerprint. Compare the fingerprint with an independently held record. In a separate clean development account run the rehearsal. Use the existing installation's Python 3.10+ and verify Xcode command line tools are usable.

```zsh
./setup-release-authority.sh --check
python3 -IB "$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py" status
./setup-release-authority.sh --check-pin "$HOME/Library/Application Support/Lemma/Remote/app/release.pub"
```

2. Make and restore-check the [encrypted offline account snapshot](RECOVERY.md). Keep both user sessions and their Tailscale settings independent.
3. From a dedicated trusted host login follow [provisioning](PROVISIONING.md). Practice enrollment and rejection without signing material. Verify blocked devices. Confirm startup after login and local suspension.
4. Only after individual approvals and key custody checks, activate the signer. Follow the iPhone steps for #2. Stop on any unexpected version. Verify service and pairing after the legacy restart.
5. In the **first worker account only**, grant its intended paired Safari browser once. If pairing is uncertain, re-pair locally first. This installs the independent supervisor from the installed bootstrap. Do not run this from a checkout.

```zsh
python3 -IB "$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py" updates-rc
```

6. Verify the agent and local chat. Select RC on the phone. Check #16 and rollback on an isolated Mac test instance before authorizing a production RC. Avoid concurrent desktop or local updater operations.

```zsh
python3 -IB "$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py" status
python3 -IB "$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py" check-chat
```

## On the iPhone

1. Turn off Wi-Fi, connect Tailscale and open the two separately bookmarked HTTPS origins in regular Safari. No certificate warnings. Test the signing passkey and reject a practice review first.
2. In GitHub compare the entire diff, CI run and SHA against the phone proposal. On the independent signer select Review and verify version, scope, notes, rollback and permissions. Cancel if uncertain. Only with explicit permission choose **Sign and publish** and verify the passkey. Save the verified object ID offline. For interrupted publication see [recovery](RECOVERY.md).
3. Separately open Lemma in the intended account. For legacy choose Check for updates and confirm only v0.7.3. Reload after restart. Later use Software updates → Release candidate → Check for updates. Verify notes, version and commit. Confirm once. Background Safari then reopen the panel. Check running version, health time, rollback and a fictional chat. Switch language and repeat. Keep the second account unchanged.
4. If needed review and confirm eligible rollback. Confirm healthy previous version and preserved pairing. Block promotion on failure. After separate stable approval verify that the final version is offered over its RC.

## Before extended travel

Use the [pass/fail checklist](TRAVEL-READINESS.md). Save the [emergency card](RECOVERY.md) offline. Any missing essential test means local support is still needed.
