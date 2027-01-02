# PR disposition after release verification

All 17 were open drafts at inspection. No closure or merge is authorized. Short IDs below identify historical snapshots. Use the full [release pins](RELEASE-GOVERNANCE.md) for authorization.

| PR | Base | Head | Classification | Eventual disposition |
|---|---|---|---|---|
| 1 | dev/instances | 1b264a0 | Superseded | Remote context carried by #16 |
| 2 | dev/instances | 08a682e | Required release source | Sign bridge first, preserve exact PR through reconciliation |
| 3 | feature/remote-read-context | 7c2c428 | Superseded | Signer in #17 |
| 4 | feature/release-authorization | e5546ed | Superseded | Provisioning in #17 |
| 5 | feature/remote-read-context | 42de9e2 | Historical reference | Continuity fixture |
| 6 | feature/deployment-rehearsal | f18392b | Historical reference | No intermediate pin adoption |
| 7 | review/history-build-policy | 5b4fefe | Superseded | Recovery in #17 |
| 8 | feature/conversation-continuity | 4959837 | Historical reference | Model fixture |
| 9 | feature/model-intelligence | e5f66ba | Historical reference | Memory fixture |
| 10 | feature/history-recovery | 478baf9 | Superseded | Memory recovery in #17 |
| 11 | feature/advanced-memory | e0390f8 | Historical reference | Mobile test synchronization |
| 12 | feature/mobile-experience | 34c119c | Historical reference | Independent devices and script comparison |
| 13 | dev/instances | 62f1264 | Superseded | RC baseline corrected in #16 |
| 14 | feature/memory-recovery | 73fda68 | Superseded | Rehearsal corrected in #17 |
| 15 | integration/0.11.0-rc.1 | 8cd5ae2 | Deferred experiment | Keep separate, preserve base, no integration |
| 16 | dev/instances | b659840 | Required release source | Sign second, consolidate application once |
| 17 | feature/candidate-rehearsal | 5dcdfa7 | Required administrative infrastructure | Preserve kit independently |

## Ordered disposition

1. Keep #2 and #16 open in the same repository against dev/instances. Their exact heads must descend from the live base. Require green push runs on each. No merge, rebase, retarget, branch deletion or base advancement during review, publication or reconciliation. Merging #2 first would change the approved base even though #2 is already an ancestor of #16. Do not rely on merged PRs remaining eligible.
2. After both authorized publications, read-backs and recovery decisions are final, preserve evidence and reachable refs. With separate permission use one merge commit for #16 into dev/instances after current checks. Close #2 as included if still open. Never replay its diff. A later stable release needs a fresh manifest PR against the then-current dev base. Promote tested stable code to main by separate PR, never by force or automatic RC promotion.
3. Keep #17 and this governance review outside application ancestry. Preserve the exact #17 head. When approved, establish a dedicated operations branch from the reviewed administrative parent (#14) with protected checks. Open a fresh consolidation PR from the reviewed governance tip containing #17, verify ancestry and journey checks and merge there only. Do not merge this review into the frozen #17 branch. Close redundant administrative reviews only after preserving refs for all fixtures and confirming fresh full-clone rehearsal.
4. Archive evidence, then close redundant children before parents where still open. Administrative order is governance review, #17, #14, #10, #7, #6, #4, #3. Application order is #13, #12, #11, #9, #8, #5, #1. Retain #15 as deferred and its base branch even after #13 closes. Check implicit GitHub closures before each step. Do not delete historical refs blindly.
