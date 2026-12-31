# Disposable deployment rehearsal

In a **full, clean development clone** with Git, OpenSSH with SSHSIG, Node 22+, Python 3.12 and, on Mac, Xcode command line tools, run the following. Keep it outside any signer VM. Use an isolated development identity. No paid service, account files, production pin, downloads or live inference required.

```zsh
./setup-release-authority.sh --rehearse
```

The wizard uses a temporary home, runs scripts/check.sh with loopback tests enabled, then deployment/rehearse.py. It runs optional mobile tests when Python Playwright and a chromium executable are already present. A skipped browser is a pending gate. The extra CI workflow checks out full history on Linux and macOS. The ordinary updater suite does not require full history or launch a nested deployment journey.

## Evidence boundaries

1. The journey copies commit 342da1b through the historical packager and runs its isolated self-test. The legacy offer and updater come from the checked-in 0.7.1 historical fixture. A private bare Git store has the actual #2 08a682e, #1 1b264a0 and #5 51a290f trees. The clone must include the sibling conversation branch. It creates a fixture-only stable promotion by changing the RC manifest. These historical pins intentionally do not follow moving PR heads. If history is missing, fetch the reviewed history in the development clone first.
2. The authority checks objects, pinned CI definitions, ancestry and manifests. PR and CI **responses** are simulated. The local fixture signs a real assertion with disposable P-256 credentials. Production authorization code signs annotated tags with disposable SSH Ed25519, pushes locally without force and verifies read-back. The GitHub App JWT/token and ref adapter have separate mocked tests. Nothing here proves live repository permission.
3. The transport redirects official Git requests only into the temporary file repository. The legacy offer, tag validation, checkout, candidate Python suites, packaging, self-tests and swaps run. Linux stands in for the Swift verifier binary. macOS builds it. A test account writes a recovery copy and plist with launchctl stubbed. The simulated paired registry uses a stub for the device signature. The phone requests RC and independently confirms each later offer. The copied bootstrap supervisor runs the replacements with a simulated fresh worker heartbeat. No browser is present during the swap. Reconnect checks running version, same pairing and pin, no source permissions, and unchanged fictional memory, document, conversation and second-account markers.
4. The simulated phone and virtual CTAP2 tests are separate from that journey. Chromium checks both locales at 375px, approval, cancellation, a dropped polling response and reconnect without duplicate installation. Apple CI uses WKWebView and native builds. Neither proves physical Safari, Tailscale or LaunchAgent recovery.

## Conversation integration

The path is 0.7.1 → 0.7.3 → 0.8.0-rc.1 → fixture 0.8.0 → 0.9.0-rc.1. Each tag is separate. The synthetic promotion is not an ancestor of #5. All proposals use the historical development base. Real releases require rechecking ancestry against the then-current branch.

For 0.9 only, the rehearsal uses a disposable signer source copy with the [pending build pin](policy/README.md). It creates scoped databases with the new desktop module while the pre-history worker is installed. It reads both using the installed candidate module locally, confirms manual rollback to 0.8.0 and return to 0.9, and checks byte preservation, pairing and running version. The harness stages an account backup, reads it in the candidate, and runs the 0.7.2 Python desktop identity action against the staged account. Worker routing and heartbeat remain simulated. No remote Work access is enabled. Physical SwiftUI, simultaneous live processes and an actual user login still need device checks.

Run #5’s separate conversation browser checks for temporary mode, reconnect and revocation. Check both authorized and revoked states for each private source. Verify restored titles, searches, citations and exports with grants off before enabling the paired browser. The service does not persist summaries. Clearing the latest temporary job is best effort over the network with an in-memory timeout.

## Failure drills

| Injection | Expected evidence |
|---|---|
| Failed/missing CI, malformed or altered proposal, SHA, dependency, expiry, rejection, origin, login, UV, replay, suspension | Refusal, no publication. Practice mode denies approval on the server. |
| Unavailable review, failed signing process, wrong pin, conflicting tag or duplicate | No replacement. A durable signed object before a failed push is reused only after matching review and fresh approval. Interrupted read-back reconciles after process recreation. |
| Offline transport, interrupted download, invalid signature, disk threshold, missing compiler, failed build/tests/package/self-test, revocation, concurrent requests | Candidate discarded or remains inactive. Live version stays unchanged. Errors identify the failing stage. New confirmation required. |
| Interrupted supervisor before or after exchange, missing startup, damaged version, stale or wrong heartbeat, lost Serve readiness | Resume health confirmation or exchange back once. The no-heartbeat case simulates both worker death and proxy outage. A missing backup or rollback exception parks the job outside the queue. No success without health. |
| Damaged copy, links, key marker, destination collision | Snapshot rejected. Only verified fresh staging can be considered for offline recovery. |

A full volume can prevent even a journal rename. A broken filesystem, repeated worker KeepAlive failures, corrupt data, failed fallback and lost authentication need local assistance. Do not repeatedly retry or disable safety checks.

## Verification matrix

| Environment | Observed or required |
|---|---|
| Codex Cloud Linux | Passed 142 tests with 6 skips including 9 nested Node tests. Chromium virtual passkey and update flows passed in both languages. |
| Simulated deployment | Four installations and both worker restores exercised with isolated repositories, real signatures, actual per-candidate Python tests and simulated external boundaries above. |
| GitHub Linux CI | [Journey](https://github.com/iandorsey00/lemma/actions/runs/53023912292) and [suite](https://github.com/iandorsey00/lemma/actions/runs/53023912188) passed on Ubuntu at kit code 1dc7f7f. Check the latest revision independently. |
| GitHub macOS CI | PR checks passed for #1, #2 and #3. Verify current kit and [bootstrap push](https://github.com/iandorsey00/lemma/actions/runs/53023126803) independently. Pending jobs are not approval. |
| Physical Mac Studio | Required for VM boundaries, true cold boot, worker sign-in, recovery agent, Fast User Switching, local models, encrypted restore and power/network drills. |
| Real iPhone | Required for private TLS, enrollment, passkey proof, reject, device denials, bilingual Safari, reconnect, rollback and mobile data. |
| Owner approval and provisioning | Required for any host/guest install, App rules, keys, device access, production signing, publication and installation. |

Re-run after any source or CI policy change. Record only commit, job result, fixture version, outcome and time. Never upload a VM, production diagnostic archive or account snapshot.
