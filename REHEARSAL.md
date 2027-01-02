# Disposable deployment rehearsal

In a **full, clean development clone** with Git, OpenSSH with SSHSIG, Node 22+, Python 3.12 and, on Mac, Xcode command line tools, run the following. Keep it outside any signer VM. Use an isolated development identity. No paid service, account files, production pin, downloads or live inference required.

```zsh
./setup-release-authority.sh --rehearse
```

The wizard uses a temporary home, runs scripts/check.sh with loopback tests enabled, then deployment/rehearse.py. It runs optional mobile tests when Python Playwright and a chromium executable are already present. A skipped browser is a pending gate. The extra CI workflow checks out full history on Linux and macOS. The ordinary updater suite does not require full history or launch a nested deployment journey.

## Integrated candidate

Both journeys pin application [b659840317200d9de28ffd769dde7c391c091795](https://github.com/iandorsey00/lemma/commit/b659840317200d9de28ffd769dde7c391c091795). A new head requires a reviewed pin change and fresh evidence. Use the [Studio handoff](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/RELEASE-CHECKLIST.md). Keep the application and this verifier in distinct worktrees.

1. Short route with only the 0.7.3 stable bridge and 0.11.0-rc.1 in the temporary tag namespace. The legacy updater installs the bridge. The bridge supervisor installs the candidate. Load the installed candidate offer controller, verify it refuses the old supervisor, run the actual local recovery refresh in isolation, then exercise explicit restore to the bridge and back before enabling new memory or adding extra devices to that registry. The return uses the legacy offer contract with the refreshed supervisor. No production publication of intermediate features is needed for this test.
2. Long route retains every prior transition, a disposable 0.10 stable promotion and the integrated candidate. Validate SQLite migrations against the candidate, both account scopes, stored preference and advanced memory restoration and explicit conversion.
3. In each route compare both packaged language pages with the actual license and notices. Use the installed worker copy and matching Mac-only controller in a separate disposable account. Preserve the primary key and RC grant. Add a temporary-chat-only peer. Require denial of peer update authority until the explicit supervisor refresh. With recovery refreshed, check that an extra device still prevents rollback to single-browser code. Grant stable only, revoke and check primary survival. This checks the registry, not physical browser key storage. Chromium signature and desktop layout checks are in the application handoff.
4. The kit and candidate regression suites separately inject interrupted downloads, builds, swaps, failed heartbeat, automatic rollback, missing backup, malformed formats and unsupported schemas. The signed journeys use a simulated healthy heartbeat and explicit downgrade. No deliberate failures on live services.

### Historical test synchronization

The old Stop test clears a replacement immediately, before its thread necessarily enters the fake model. An isolated 60-run sample reproduced three false failures in #9 and none in the integrated build. In the long route only, the temporary repository applies the test_history.py diff from #9 to #11 to the 0.9.0, 0.9.1 and 0.10.0 fixture series. The added barrier requires the replacement call before clear. It retains both cancellation and call-count assertions. Each changed tree is a new fixture SHA printed beside the original and reviewed and signed **after** the change. No runtime file or pinned CI script changes. Bootstrap and final candidate are always the exact reviewed Git objects. No test failure is retried automatically.

To independently exercise the original intermediate RC commits and their original tests, use the following in the same full disposable checkout. This path retains the timing race and can fail. Never ignore an unexpected failure.

```sh
HOME="$(mktemp -d)" python3 -B deployment/rehearse.py --original-tests
```

## Evidence boundaries

1. The journey copies commit 342da1b through the historical packager and runs its isolated self-test. The legacy offer and updater come from the checked-in 0.7.1 historical fixture. A private bare Git store has the actual #2 08a682e, #1 1b264a0, #5 42de9e2, #8 4959837 #9 e5f66ba and the pinned integrated trees. The clone must include the pinned application commits. Stable promotions are fixture-only manifest changes. These historical pins intentionally do not follow moving PR heads. If history is missing, fetch the reviewed history in the development clone first.
2. The authority checks objects, pinned CI definitions, ancestry and manifests. PR and CI **responses** are simulated. The local fixture signs a real assertion with disposable P-256 credentials. Production authorization code signs annotated tags with disposable SSH Ed25519, pushes locally without force and verifies read-back. The GitHub App JWT/token and ref adapter have separate mocked tests. Nothing here proves live repository permission.
3. The transport redirects official Git requests only into the temporary file repository. The legacy offer, tag validation, checkout, candidate Python suites, packaging, self-tests and swaps run. Linux stands in for the Swift verifier binary. macOS builds it. A test account writes a recovery copy and plist with launchctl stubbed. The simulated paired registry uses a stub for the device signature. The phone requests RC and independently confirms each later offer. The copied bootstrap supervisor runs the replacements with a simulated fresh worker heartbeat. No browser is present during the swap. Reconnect checks running version, same pairing and pin, no source permissions, and unchanged fictional memory, document, conversation and second-account markers.
4. The simulated phone and virtual CTAP2 tests are separate from that journey. Chromium checks both locales at 375px, approval, cancellation, a dropped polling response and reconnect without duplicate installation. Apple CI uses WKWebView and native builds. Neither proves physical Safari, Tailscale or LaunchAgent recovery.

## Conversation integration

The path is 0.7.1 → 0.7.3 → 0.8.0-rc.1 → fixture 0.8.0 → 0.9.0-rc.1 → fixture 0.9.0 → 0.9.1-rc.1 → fixture 0.9.1 → 0.10.0-rc.1 → fixture 0.10.0 → 0.11.0-rc.1. Each tag is separate. Synthetic promotions are outside the application branch ancestry. All proposals use the historical development base. Real releases require rechecking ancestry against the then-current branch.

From 0.9 onward the rehearsal uses a disposable signer source copy with [pending build pins](policy/README.md). It creates scoped databases with the new desktop module while the pre-history worker is installed. It reads both using the installed candidate module locally, confirms manual rollback to 0.8.0 and return to 0.9, and checks byte preservation, pairing and running version. The harness stages an account backup, reads it in the candidate, and runs the 0.7.2 Python desktop identity action against the staged account. Worker routing and heartbeat remain simulated. No remote Work access is enabled. Physical SwiftUI, simultaneous live processes and an actual user login still need device checks.

Run #5’s separate conversation browser checks for temporary mode, reconnect and revocation. Check both authorized and revoked states for each private source. Verify restored titles, searches, citations and exports with grants off before enabling the paired browser. The service does not persist summaries. Clearing the latest temporary job is best effort over the network with an in-memory timeout.

After the first staged restore, the journey checks the stable 0.9.0 fixture and installs the #8 runtime. Both readers must open fresh Personal and Work restores, including a persisted Fast preference in #8. The rehearsal compares the offline migration excerpt byte-for-byte with the pinned #8 implementation and checks the schema definitions against #5. Any drift requires review before updating the fixture.

## Memory integration

The journey verifies that deployment/memory_format.py matches the pure validation blocks in the pinned memory reader. It never imports code from an archive. After the last candidate installation it enables advanced memory in a separate disposable account, saves one fictional fact in each scope, snapshots and restores both files, checks the installed reader, then explicitly converts the staged files to legacy format and reads them with the actual 0.9.1 desktop controller. The stable fixture tags exist only in the temporary repository. No production policy change is part of this test.

Run the [independent memory tests](https://github.com/iandorsey00/lemma/blob/e5f66ba/MEMORY.md#independent-codex-local-retest) separately against the application checkout. Physical encrypted media, Safari, real account ownership, crash recovery and manual consent remain local gates. The recovery branch itself does not include the new application.

## Codex Local defect retest

Use clean development worktrees with disposable homes and fictional data. Never point the tests at live account storage. Run from this recovery checkout in a full clone with both application commits available.

```zsh
HOME="$(mktemp -d)" python3 -B -m unittest -v test_deployment
./setup-release-authority.sh --rehearse
```

Run separately on #5 and #8. The browser command requires existing Playwright and Chromium. Replace the executable path for the test machine.

```zsh
LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
HOME="$(mktemp -d)" python3 -B scripts/check_history.py "/Applications/Chromium.app/Contents/MacOS/Chromium"
```

- In isolated Safari check both languages. Stop after the first visible temporary text. The partial reply should vanish immediately and late polling should fail. Repeat with Clear, reload, navigation and Forget browser. Test a dropped network connection and allow one minute without polling plus the half-second watcher interval. Confirm no temporary record or memory. A saved generation must still reconnect and a saved Stop keeps its checkpoint.
- In a disposable schema-2 copy set only user_version to 1. Check that backup and restore both reject it, create no verified destination and leave originals untouched. Check both genuine versions, the model extension, interrupted migrations, committed WAL data and uncommitted writes. Repeat on owner-enforcing encrypted test media before adoption.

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
| Codex Cloud Linux | Ran 146 tests with 6 skips including 9 nested Node tests. Chromium virtual passkey and update flows passed in both languages. |
| Simulated deployment | Eight installations and both worker restores exercised with isolated repositories, real signatures, actual per-candidate Python tests and simulated external boundaries above. |
| GitHub Linux CI | [Journey](https://github.com/iandorsey00/lemma/actions/runs/53023912292) and [suite](https://github.com/iandorsey00/lemma/actions/runs/53023912188) passed on Ubuntu at kit code 1dc7f7f. Check the latest revision independently. |
| GitHub macOS CI | PR checks passed for #1, #2 and #3. Verify current kit and [bootstrap push](https://github.com/iandorsey00/lemma/actions/runs/53023126803) independently. Pending jobs are not approval. |
| Physical Mac Studio | Required for VM boundaries, true cold boot, worker sign-in, recovery agent, Fast User Switching, local models, encrypted restore and power/network drills. |
| Real iPhone | Required for private TLS, enrollment, passkey proof, reject, device denials, bilingual Safari, reconnect, rollback and mobile data. |
| Owner approval and provisioning | Required for any host/guest install, App rules, keys, device access, production signing, publication and installation. |

Re-run after any source or CI policy change. Record only commit, job result, fixture version, outcome and time. Never upload a VM, production diagnostic archive or account snapshot.
