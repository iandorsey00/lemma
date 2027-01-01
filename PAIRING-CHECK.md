# WebKit pairing release gate

**Hold 0.11.0-rc.1 for physical Safari checks.** This review starts at PR #13, commit 62f1264ef488a2aabf0d833ff1f92274457b8e9d. The published candidate branch and the recovery kit's pin stay separate. A new reviewed integration SHA, matching kit rehearsal and exact CI evidence are required before authorization.

## What the evidence means

- The independent Apple Silicon report observed ordinary IndexedDB records and key generation succeeding, then a stall while saving an ECDSA P-256 key pair. This also happened outside Lemma, before a challenge or enrollment reached the server. Reported contexts included Playwright WebKit 2413 and an Apple nonpersistent WKWebView. The Chromium control succeeded. This does not establish the behavior of ordinary Safari.
- Apple's [WKWebsiteDataStore contract](https://github.com/WebKit/WebKit/blob/d1a4179a0acd1b1a212c7e3b460c2c7bc00974b5/Source/WebKit/UIProcess/API/Cocoa/WKWebsiteDataStore.h#L39-L59) explicitly excludes disk writes for nonpersistent stores. Playwright's [isolated contexts](https://github.com/microsoft/playwright/blob/v1.66.1/docs/src/api/class-browsercontext.md) also have no persistent profile. An ephemeral store should still support operations during its lifetime. A stall is different from expected loss on close. Use a new dedicated profile directory and reopen it to test persistence. Playwright [1.66.1](https://github.com/microsoft/playwright/blob/v1.66.1/packages/playwright-core/browsers.json) targets WebKit 2413 subject to platform overrides. Record the installed revision.
- WebKit [creates a serialized value during put](https://github.com/WebKit/WebKit/blob/d1a4179a0acd1b1a212c7e3b460c2c7bc00974b5/Source/WebCore/Modules/indexeddb/IDBObjectStore.cpp#L350-L354). CryptoKey [wrapping can use synchronous IPC](https://github.com/WebKit/WebKit/blob/d1a4179a0acd1b1a212c7e3b460c2c7bc00974b5/Source/WebKit/WebProcess/WebCoreSupport/WebCryptoClient.cpp#L41-L51). Even [a worker can wait for the loader](https://github.com/WebKit/WebKit/blob/d1a4179a0acd1b1a212c7e3b460c2c7bc00974b5/Source/WebCore/workers/WorkerGlobalScope.cpp#L535-L551). These are plausible blocking boundaries in upstream source. No stack sample identifies the precise cause on the reported machine.
- A [hosted ARM64 macOS reproduction](https://github.com/iandorsey00/lemma/actions/runs/53188593100/job/164708467809) reached key-put without observing key-put-returned in both **page** profiles. Disregard the original Blob worker results from that run because of a separate fixture issue. The [corrected Linux run](https://github.com/iandorsey00/lemma/actions/runs/53189095475/job/164710051595) completed all six storage cases. The upstream [Cocoa WebCrypto master key path](https://github.com/WebKit/WebKit/blob/d1a4179a0acd1b1a212c7e3b460c2c7bc00974b5/Source/WebCore/crypto/cocoa/SerializedCryptoKeyWrapCocoa.mm#L172-L203) uses the Keychain. These differences warrant platform testing. Do not change or unlock credentials for this probe.
- The native SoftwareSmoke check exercises localized DOM behavior with simulated signed responses. It cannot certify enrollment. Safari, a Home Screen web app, a persistent embedded store and a Playwright profile can differ in origin, storage partition, permissions, key services and lifecycle. Do not classify private browsing by probing storage quotas.

## Storage and enrollment

Only the generic, same-origin dedicated worker script is added to the static assets. The bridge installer can deliver it via the Python module allowlist. The worker response forbids network connections. Production keeps the private Serve identity check, strict origin and nonce requirements, signature verification and per-device grants. The offline fixture dispatches only known static GETs and the POST challenge without browser signatures.

The worker opens the existing lemma-trust database, reads the browser and legacy pending slots and locally verifies possession against the matching public point. Keep the original pair of CryptoKeys, with a nonexportable private key. The probe also tests storing the private CryptoKey alongside public bytes. That alternative still requires private-key serialization and breaks the bootstrap client's publicKey reader on rollback. Do not use it for enrollment. A Web Lock serializes writers and the worker checks the previously observed public identities under the lock. A stale form must reload. A new transaction replaces a previously rejected key only with explicit confirmation. Losing browser site data is outside this guarantee.

Enrollment waits for transaction completion, closes the writer and uses a fresh worker and connection to prove a read-back key with a random local sign/verify test. Only then can the page challenge the server and send a pairing code for that new key. No post-enrollment key promotion is required. Requests carry the same signed protocol as before. If the acknowledgement is lost, use **Check this browser** or reload. The app first tries signed resume, never automatically resends a code. The server refuses a previously enrolled key before touching another invitation. A failed local write or verification sends no new-key enrollment. A rejected invitation can still spend an attempt. In a previously paired profile, signed checks of the old identity can precede replacement.

A ten-second page watchdog retires an unresponsive worker and ignores late results. This cannot preempt blocked browser IPC, guarantee a durable filesystem flush, undo an already committed local transaction or recall a POST received by the Mac. Signing remains local to the worker. No private key is exported, passed through the page or downgraded to a bearer secret. No new analytics, error uploads or diagnostic logs. Keep limits on attempts and invitations. Never use production codes in tests.

| Local status | Action |
|---|---|
| worker, support, open, read or lock | Use an updated regular browser with website storage allowed. Close competing tabs and check again. |
| generate, write, commit, verify, changed or sign | Check the named device on the Mac before trying another code. Never bypass key validation. |
| A stage ending in -timeout | The page retired a worker. If the page itself froze, close the test tab. |
| challenge, rejected or response | Verify connectivity and the Mac's device list. Check the existing browser first. Revoke any orphan before issuing a replacement. |

A successful same-session read cannot predict eviction or loss after a private session ends. WebAuthn would require a new, independently reviewed relying-party and request protocol, including user-presence and background polling decisions. A native Keychain client would require a separate client and trust design. Neither is a transparent replacement for the current browser protocol. Storage persistence requests alone cannot correct CryptoKey serialization.

## Physical Safari handoff

Use a dedicated disposable origin. The [standalone bilingual page](scripts/pairing-probe.html) has no dependencies, service worker, external requests, analytics, pairing codes or server enrollment. It stores generated keys only in its own test database. It is excluded from the installed worker's public routes. Avoid file URLs, previews, production origins and real browser profiles. Use an isolated macOS test login. Run only the following loopback server from the review checkout for Mac Safari.

```zsh
probe=$(mktemp -d)
cp scripts/pairing-probe.html "$probe/index.html"
python3 -I -m http.server 8765 --bind 127.0.0.1 --directory "$probe"
```

Open http://127.0.0.1:8765/ in the test account. Stop with Control-C. An iPhone cannot reach the Mac's loopback URL. For iPhone use a separately approved private HTTPS test origin serving only this file. Never open a public port or change production Serve settings for this test.

1. In regular Safari run Worker → Original pair. Check the counter, progress, commit and proof. Reload and choose Check after reload. Fully quit and reopen the same origin and check again. Verify the corresponding prove-original label. Remove test data and verify the empty state.
2. Repeat Worker → Private key + public bytes for comparison. Expect prove-point. Test Page → Original pair last in a disposable tab with work saved elsewhere. A synchronous browser hang can stop the counter and timer. Use another clock and close the tab on a stall. Record only environment, storage mode, stage and outcome.
3. Compare private browsing and Home Screen independently. Test reload while each profile remains open. After a private session ends, absence of data can be expected. Never rely on that profile for persistent trust. If using an embedded test harness, compare a fresh WKWebsiteDataStore identifier with .nonPersistent() in isolation.
4. In a throwaway paired installation, use fictional data, no privileged grants and a disposable invitation. Verify one registration, signed reload, full restart, revocation and independent second device. Check English and Chinese. No actual code, private URL, key, screenshot of account data or raw error details in reports.
5. Block rollout if ordinary Safari cannot complete enrollment, freezes, loses the identity across restart, duplicates a registration or retains access after revocation. An unresolved failure on a supported client needs review even if another engine passes.

## Automated retest

Use an existing Python Playwright environment and installed browsers. Set PLAYWRIGHT_BROWSERS_PATH to the existing browser cache before switching to a temporary home. Run outside a production account, signer or active app. The standalone runner uses a separate process per matrix cell and an external timeout. Treat every timeout as unresolved.

```zsh
(
  set -eu
  export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
  export HOME="$(mktemp -d)"
  python3 -m playwright install --dry-run webkit
  python3 -B scripts/probe_storage.py --engine webkit
  python3 -B scripts/check_pairing.py --engine webkit
)
```

For Chromium use --engine chromium and, if needed, --executable with the installed browser path. Run scripts/check_history.py with that executable for signed history, asset routing, disconnection and revocation. The app fixtures use real browser signatures and a disposable registry. Keep the original history and direct bridge rehearsals separate from device acceptance.
