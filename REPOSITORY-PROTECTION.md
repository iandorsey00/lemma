# Household GitHub protection · disabled preview

The MacBook owner publishes one approved tag from a clean Git client. No dedicated GitHub App, VM, online signing service or Actions publisher. [Preview all five rules](governance/disabled-preview.json). The [generator](governance/protection.py) only prints templates or issues GETs. No administrator credential belongs in the kit.

## Expected behavior

| Coverage | Rules | Exceptions |
|---|---|---|
| All branch history | Every branch including scratch, nested paths and future names. Block force pushes and deletion. | None |
| Branch integrity | All branches except the two scratch namespaces. Require PR, resolved threads, up-to-date checks, merge commits only. Zero mandatory approvals for a sole human. | None |
| Owner changes | Same branches. Restrict creation and updates to the sole owner. | Admin role only on this rule. Creation needs an always exception. The separate integrity layer still blocks direct updates. |
| Immutable versions | All flat v* tags, including stable, RC and development. Restrict updates and deletion. | None, even owner |
| Owner publication | Same tags. Restrict creation. | Sole repository admin only on this creation rule |

Five layers keep exceptions out of the safety rules. Confirm RepositoryRole 5 resolves to the sole admin in Settings. If any actor, pattern or composition is unavailable, stop. An owner credential delegated to an agent is indistinguishable from owner activity. Remove such delegation before relying on this design.

- Current inventory includes main, dev/instances, feature, fix, review and integration branches. All existing branches match. New names, including release and operations, default to protected. Use `work/<topic>` and `codex/<topic>` for ordinary development, including nested paths. Only these namespaces are excluded from the PR and owner gates. Never use them as policy, workflow or deployment trust roots. Promote reviewed release heads to a covered branch before authorization. Keep frozen heads unchanged.
- Blocked deletion means keep even scratch branches for audit or use forks to avoid clutter. To seed a new protected branch, use an already checked commit and test creation in the trial first. If strict checks prevent seeding, stop for review. Never relax protection on main to accommodate a new branch.
- Other tags, including slash names, have no release role and are outside this protection. The updater only accepts flat version names. GitHub checks actor and ref, not SSH signature, content or intent. Even an admin can create an unsigned tag. Clients must verify the existing pin.
- Required check contexts are `test (ubuntu-latest)` and `test (macos-latest)` from GitHub Actions ID 15368. Verify recent producers. Require both journey jobs separately for operations. The signer review also validates successful **push** evidence for the exact head and pinned scripts. Check names alone cannot identify trusted workflow contents.

## Permissions

| Actor | Access |
|---|---|
| Owner | Sole admin for Settings and recovery. Use interactive GitHub authentication for the exact tag push. Prefer a short-lived, selected-repository fine-grained token with Contents read/write and mandatory Metadata read if supported. No administration, workflow or Actions write on the publication credential. Contents write can affect other refs. Revoke it after use. Confirm owner attribution and actual tag bypass with equivalent credentials in the trial. |
| Developer or Codex | Prefer forks, or reviewed patches. If needed a non-admin selected-repo integration with Contents write for scratch refs, PRs write and checks/Actions read. No workflow write, owner session, administration, secrets, bypass or signing material. A fork PR is never a release input. |
| CI | GitHub-hosted disposable runners. Contents read only for test and journey. Archived unsigned prep additionally uses PRs and Actions read. No secrets, write, OIDC or protected environment access. Disable Actions creating or approving PRs. Require approval from all external contributors. |
| Inspector | Public read for PRs and CI. Metadata read for inventory. Owner checks unavailable settings privately with Administration read. Administration write only for separately approved configuration changes. |

Review all workflow, build/test script, manifest, module list, updater, authority, governance and deployment diffs personally. Rulesets do not filter individual paths on this public plan. Same-repository scratch pushes may execute changed workflows. Read-only defaults are not permission ceilings. Keep secrets and self-hosted runners out. Restrict actions to checkout v4, setup-python v5 and setup-node v4 where supported. Review any broader allowlist. Do not change pinned CI inputs to accommodate new settings.

## Read-only verification

```sh
python3 -B governance/protection.py --preview | cmp - governance/disabled-preview.json
python3 -B governance/protection.py
```

The public personal repository reported no visible rulesets or protected branches. Administrative Actions settings remain unverified. Unknowns or changes from the unprotected baseline intentionally cause nonzero inventory exit. Check classic protection, hidden rules, installed apps, deploy keys, automation sessions and Actions permissions privately. Repository branch and tag rulesets are available with GitHub Free for public repositories. No paid environment, enterprise evaluation feature or push ruleset is assumed. Recheck on ownership or visibility changes.

## Disposable trial and later owner decision

The local test uses real Git pushes into an isolated bare repository with a test-only receive hook. It models ref coverage and actor, PR and CI decisions with fictional inputs. It cannot prove GitHub glob semantics, role resolution, token attribution or enforcement. All five payloads passed structural validation against the GitHub REST ruleset creation schema. No hosted trial or live activation is implied. The additional universal layer closes the scratch history gap while leaving ordinary development possible. If every branch must require CI before every push, remove the scratch exclusions from both gates and use forks exclusively after a new trial.

1. With separate permission use a disposable public personal repository, synthetic workflow and test credentials. Export its original settings. Verify owner account recovery, two-factor backup and a second authenticated session. Do not test mutations on Lemma.
2. In Settings → Rules → Rulesets enter the five templates individually as Disabled. Compare actors, targets, exclusions, job producers and no-bypass layers. Check matching examples including main, dev/instances, future release, nested scratch and non-scratch refs. Activate only in the disposable trial.
3. Verify scratch fast-forward works but force updates and deletion fail even there. Verify owner and non-admin direct updates, failed/stale checks, non-admin merge, force push and protected deletion are denied. Verify sole-owner merge after both current checks. Verify protected branch creation by owner at a checked SHA and denial for the development integration. Verify the non-admin integration and Actions cannot create stable or RC fixture tags. The owner should create each once and even the owner must fail to move or delete it. Inspect attribution in Rule Insights.
4. If the trial passes and live changes are separately approved, suspend publication, save existing settings privately and check for overlaps. Apply only these reviewed disabled rules in Settings. Compare by name and recorded IDs. Enable immutable versions then owner publication, all branch history, branch integrity then owner changes. Check effective coverage after each. Never overwrite unrelated rules. Do not test destructive operations on live refs.
5. For lockout, freeze releases, revoke suspect sessions and use the independent owner session to disable only the offending new rule by ID. Restore prior Actions settings, compare refs and investigate before re-enabling. Keep tag immutability intact. Use GitHub account recovery if necessary. Never replace a published tag.

[GitHub rulesets and plans](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) · [available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) · [REST](https://docs.github.com/en/rest/repos/rules)
