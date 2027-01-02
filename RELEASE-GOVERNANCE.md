# Phase 8B.2 release decision

**Hold publication.** Keep the application frozen. Use the isolated online VM for Phase 8B.3. The offline alternative remains deferred. Nothing here grants permission to change GitHub, approve a digest, sign, publish or install.

| Input | Reviewed Git commit | Use |
|---|---|---|
| dev/instances | `46e0ba9a9db69f05a6e69171bc03fe50a3e8402c` | Fixed base for both proposals |
| #2 | `08a682e4c47ed8fd055b5981cba7bf962bd803c6` | v0.7.3 stable bridge |
| #16 | `b659840317200d9de28ffd769dde7c391c091795` | v0.11.0-rc.1, first account only |
| #17 | `5dcdfa7f57d7302137ab55deebce35ad82216305` | Administrative source, never an application tag |

Physical Safari, device isolation and disposable LaunchAgent recovery were accepted independently for the frozen baseline. This review rechecked Git objects and push evidence. Neither establishes production signing readiness.

## Separate decisions

1. Use the [frozen distribution plan](LICENSE-REVIEW.md). Confirm direct rights for notice-free delivery and downstream notice packaging before public tagging. Hold any channel with unmet third-party obligations. Keep the rights record private.
2. Prove [GitHub protections](REPOSITORY-PROTECTION.md) and [online authority readiness](SIGNING-READINESS.md) before enabling publication. Keep the owner in control of merges and credentials. Review the [candidate-only digest](BUILD-POLICY-REVIEW.md) independently. A governance PR or rehearsal grants no release authority.
3. Require two distinct **Sign and publish** decisions on the private origin, one per tag. Compare PR, SHA, base, manifest, version, CI, changes, rollback and expiry against independent GitHub evidence. The current interface couples signing and publication. Decline if either is unauthorized. Never request signature alone. Verify the published tag object, commit and pinned SSH signature independently and retain the object ID privately. A GitHub Release page is a separate distribution decision.
4. Supervise 0.7.1 → 0.7.3 first. Confirm backups, pairing, health, installation consent and independent recovery before the RC. Separately approve the candidate build policy before preparing the RC. Confirm RC opt-in on the first account only. Keep the second account Stable. Refresh controller and recovery locally before enabling additional update devices. Keep 0.7.3 the highest stable until every legacy updater has bridged or has a separately trusted recovery plan.
5. Keep both PRs open and the base fixed through read-back and any reconciliation. Follow [PR disposition](PR-DISPOSITION.md) only after authorization. Future stable promotion requires a new manifest, review and authorization.

Stop for unexpected refs, stale evidence, loss of trust, conflicting tags or a missing notice path. Suspend first. Never repair a published tag in place. [Owner checklist and Studio handoff](OWNER-CHECKLIST.md)
