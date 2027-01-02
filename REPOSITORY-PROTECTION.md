# Repository protection · owner preview

[Four disabled templates](governance/disabled-preview.json) · [GET-only inventory and generator](governance/protection.py)

**No rules have been applied.** The preview uses a sample publisher ID. Never activate a sample actor. Select the installed App by identity and verify its numeric ID independently. Do not give a development agent owner credentials.

| Attempt after all four rules are active | Expected outcome |
|---|---|
| Contributor opens a PR from a feature branch | Allowed. CI runs subject to fork approval. |
| Sole admin merges a current PR with resolved threads and both required checks | Allowed via merge commit. No second approver needed. |
| Bot merges, owner pushes directly, or anyone bypasses CI, force-pushes or deletes a covered branch | Denied. Settings changes remain a privileged recovery action. |
| Owner, Codex or Actions creates a version tag | Denied. Only the dedicated publisher can create it. |
| Publisher creates a new stable or RC tag | Allowed by GitHub. The independent signing service must still verify the proposal and owner approval. |
| Anyone including the publisher replaces or deletes a matching tag | Denied. Recovery uses a new version. |

These are expected outcomes to test. A PR-only bypass on the update rule never grants a bypass on branch integrity. Likewise the App creation bypass never grants an exception on immutable versions.

## Read-only evidence

At review, the public personal repository ID was 1519017318. Default branch main, merge commits enabled, automatic branch deletion off. All 20 branches including this review branch reported unprotected at the follow-up inspection. The visible rulesets list including parents was empty. Effective rules for main and dev/instances were empty. The tags endpoint returned no tags. Administration endpoints for classic branch protection, Actions policy, token defaults and fork approval returned 403. These values remain **unknown**. Repository role flags do not prove integration access. Verify all Settings tabs as owner, including any hidden disabled rules, collaborators, installed apps, deploy keys, runners, secrets and environments. Never share those exports.

Use GitHub branch and tag rulesets. They layer, can be disabled individually and cover tag creation. Only one classic branch protection rule applies at a time and it cannot replace the tag design. Public GitHub Free supports repository branch and tag rulesets. No paid environment, enterprise evaluation mode, organization workflow rule or push ruleset is assumed. Re-evaluate coverage before changing visibility or ownership.

## Permissions and cost

| Actor | Minimum access for this plan | Boundary |
|---|---|---|
| Public reviewer | Public contents, PRs and Actions checks read. Use Metadata read for branch and ruleset listings. | Read classic protection and Actions settings with Administration read or inspect privately as owner. No write token for review. |
| Owner | Personal repository admin for Settings and recovery. Ruleset and Actions administration APIs require Administration write. Regular merge requires contents write plus the PR-only role exception. | Keep two-factor recovery and a second trusted session. No permanent exception to CI or immutable tags. Verify no other principal shares the exception. |
| Codex or contributor | Prefer fork contents write and upstream PR submission. For an installed same-repo integration use selected repository Contents write and Pull requests write only when branch submission requires them. Checks and Actions read for review as needed. | No administration, workflow write, secrets, publisher identity or bypass. Contents write is broader than a branch. Prefer fork or local patches if the integration acts as owner. Use same-repository reviewed release heads for signing. |
| GitHub Actions | Test and journey use contents read. The kit's unsigned preparation additionally uses actions read and pull-requests read. | No write, OIDC issuance, secrets, administration or bypass. The checks originate from GitHub Actions App 15368. |
| Publisher | Dedicated installed GitHub App, only this repository, mandatory Metadata read and Contents read/write. The service requests a repository-limited installation token with contents write. | Creation exception only. No workflow write, administration, bypass on branch or immutability rules, App key in Actions, or broad personal token. |

No plan upgrade is required for these branch and tag rulesets in this public personal repository. GitHub Free does not provide every private-repository feature. Recheck before migration. No paid evaluation mode is required. A disposable trial verifies server behavior that schema validation cannot prove. [GitHub App permission reference](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)

## Local preview only

Use a trusted full clone, Python 3 and gh. The first command performs GETs only. Unknown fields, a full result page or departure from the initial unprotected baseline stop automated clearance. After adoption a nonzero result is expected. Compare all rule details in Settings, including bypass actors. Do not rerun creation against an existing name.

```sh
python3 -B governance/protection.py
```

```sh
python3 -B governance/protection.py --preview 123456
```

123456 is a **fictional** numeric App ID. Substitute the actual dedicated publication App ID only in the private review. Never use the installation ID, client ID or Actions ID. This prints an array of disabled REST request examples. It cannot write. All four examples passed local shape validation against GitHub's REST create-ruleset schema. That does not establish account support or enforcement. There is no assumed server dry-run. Never upload the array directly.

## Exact desired state

Branch targets are `main`, `dev/instances`, `operations`, `release/*`, `release/**/*`, `integration/*`, `integration/**/*` and the four named heads `feature/release-bootstrap`, `fix/rc1-acceptance`, `fix/rc1-recovery` and `review/release-governance`. Both tag rules target `refs/tags/v*` with no exclusions, including non-version names beginning with v but excluding slash-separated names. The updater accepts only flat version names. The generator supplies full refs. Reserve these prefixes. A single star excludes slashes. Validate matches for nested names. Neither outside feature branches nor new branch creation are a trusted release source by name alone. Create release branches only from reviewed commits by owner procedure. Keep write access owner-only apart from audited integrations. If other writers become necessary, add and test a separate owner-only creation gate first.

| Ruleset | Rules | Bypass |
|---|---|---|
| Lemma branch integrity | Require a PR, merge commits only, resolve threads, dismiss stale approvals, zero mandatory approvals, no last-push or code-owner approval. Require up-to-date checks from GitHub Actions ID 15368 with exact contexts `test (ubuntu-latest)` and `test (macos-latest)`. Block deletion and force pushes. | Empty, including admin |
| Lemma owner merge | Restrict updates on those same branches | Repository admin through pull requests only. Confirm role 5 resolves to the sole owner in the UI. No broad write or bot role. |
| Lemma immutable versions | Restrict updates and deletions of `refs/tags/v*`, covering stable, RC and dev | Empty, including signer |
| Lemma publisher only | Restrict creation on exactly the same tags | Dedicated installed GitHub App only, always, on this creation rule alone |

The owner reviews the entire diff before using Merge. Restricting updates separately keeps CI and PR requirements applicable to the owner. Validate those semantics in a disposable personal repository first. If the actor, role or PR-only mode cannot be selected or does not work, stop. Do not substitute all admins for the publisher. The publisher can still create arbitrary matching tags on credential compromise. Rulesets cannot enforce release semantics, SSH trust, or WebAuthn. Contents write also reaches unprotected refs. Never trust a tag based on name alone.

## Workflow and owner control

Under Settings → Actions → General restrict allowed actions to the reviewed dependencies where possible. The current kit requires `actions/checkout@v4`, `actions/setup-python@v5` and `actions/setup-node@v4`. A blanket GitHub-authored actions option covers more than those three. Review any broader access explicitly. Keep read-only default token, disable Actions creating or approving PRs, require approval for all outside contributors and use disposable GitHub-hosted runners. No production secrets or publishing credentials in Actions, including same-repo branches. Defaults alone cannot constrain a malicious workflow requesting broader permissions. Avoid write-enabled automated sessions and user tokens impersonating the owner. Use branch-scoped work or forks and review patches manually. GitHub cannot distinguish a delegated owner session from its human. Revoke broad unattended access before relying on the gate.

Inspect .github/workflows, scripts/check.sh, scripts/build-mac.zsh, scripts/test-mac.zsh, release-manifest.txt, web_modules.txt, updater, authority, policy, governance, deployment and wizard diffs separately. Inspect dependencies and candidate tests too. Require both journey matrix jobs as a manual operations gate. They do not exist in application checks. Both required test names were observed on #16. Confirm recent successful producers in Settings before enabling. The signer independently requires the exact push SHA, job labels and check step. Status names alone can be reused. Existing action refs are mutable major versions. Plan SHA pinning in a future independently reviewed CI policy update. Do not enable an incompatible SHA-only switch now. Main lacks the preparation workflow. Do not assume workflow_dispatch is available. Use the independent VM review.

## Owner-only adoption and reversal

1. Suspend publishing. Record a private export of existing rule IDs, targets, bypass lists, Actions settings and branch heads. Verify independent owner account recovery, Settings access, two-factor recovery and a second authenticated session. Keep automatic branch deletion off. Stop on overlaps or unexpected settings.
2. In a throwaway personal repo reproduce the proposed rules and representative refs. Test owner PR merge after current checks, denial of direct push, stale checks, non-owner merge, force push and deletion. Verify only the test App can create a disposable matching tag and even it cannot replace or delete. Never test destructive operations against live refs. Confirm actual App attribution, including Git over HTTPS. Do not use a production key.
3. After explicit approval, Settings → Rules → Rulesets → New branch or tag ruleset. Enter each template by name, target patterns, rules and actor via the UI. Save **Disabled**. Compare exported JSON semantically, including exclusions and actor labels. Reuse only exact matches, otherwise stop for new review. Do not replace unrelated protections.
4. With publication still disabled and the App installed, activate immutable versions and publisher only, then branch integrity and owner merge, one at a time. Check matching refs and Rule Insights after each step. Apply the reviewed Actions choices separately. No test pushes or tags to production. Confirm the open heads, CI, independent signer review and read-only inventory remain usable. Do not update a frozen head to satisfy a merge check.
5. If locked out, use the independent owner session. Suspend the authority and revoke publisher access first. Disable only the new conflicting ruleset by recorded ID in Settings. Restore prior Actions settings if needed. Leave version immutability intact where possible. Compare refs and logs, resolve tampering, retest in isolation before re-enabling. If admin access is lost recover the account through GitHub Support. Never work around a rule by moving a release tag.

Sources checked in the [official docs source](https://github.com/github/docs/tree/42fad8b6b5dc797ce1d89824228c5ef51e6b315e/content/repositories/configuring-branches-and-merges-in-your-repository) and [OpenAPI](https://github.com/github/rest-api-description/blob/f6e4f83cce295bae027f1e53bb6d36c97c945f5e/descriptions/api.github.com/api.github.com.json). See [rulesets and plans](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets), [available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets), [classic protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [Actions settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository) and [REST](https://docs.github.com/en/rest/repos/rules).
