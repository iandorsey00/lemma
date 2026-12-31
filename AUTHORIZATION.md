# Authorizing a Lemma release from an iPhone

For the reviewed guest layout, console-only setup, key-free passkey practice and restore procedure use [provisioning](PROVISIONING.md) and [recovery](RECOVERY.md). The kit keeps signing keys outside the state backup. Use its fixed private paths in place of the illustrative configuration below.

## Decision

Use a **dedicated signing VM** on the existing Mac Studio, with a separate private HTTPS origin, an owner passkey and a repository-specific GitHub App. The phone authorizes a short-lived proposal. OpenSSH signs one annotated tag inside the VM. The publisher pushes only that object and verifies it again from GitHub. The paired Lemma browser makes a separate installation decision.

This is a **prototype**. No VM, passkey, production signer, GitHub App or paid service has been provisioned. The working tests use disposable keys, local Git transport and a virtual authenticator. A real deployment requires trust in the Mac host administrator, VM, private DNS/TLS, phone and signer installation. The Mac host can inspect guest memory. If the host itself is outside the trust boundary, use a separate device.

### Options and cost

Amounts below are incremental USD estimates for one owner per month / per year. The $0 scenarios assume existing equipment, connectivity, electricity budget, no additional licensed seats and free standard runners in the public repository. For a continuously running guest, add **0.73 × extra watts × local USD/kWh** monthly or **8.76 × watts × rate** yearly. At 5 extra watts and $0.20/kWh that is about $0.73 / $8.76. Measure actual power before budgeting. Hardware acquisition, backup storage and operator time are additional.

| Approach | Key and human approval | Compromise boundary | Owner setup, travel and recovery | Incremental recurring cost |
| --- | --- | --- | --- | --- |
| **Mac Studio, isolated VM** | Existing SSH Ed25519 key if usable in the guest, user-verified passkey per release | Separate OS, network identity and secrets from both worker accounts. Host administrator remains trusted. Repo or CI cannot directly sign. | Provision once locally, bookmark in Safari, patch guest and rehearse boot. Restore from offline backup or suspend on lost phone. | **$0 / $0** under assumptions, plus power |
| Dedicated signer device | Same code and pin if the existing key can move securely | Survives worker and Mac host compromise. Physical theft and device updates matter. | Separate maintained computer and private connection. Restore from backup. Phone-only after setup. | $0 / $0 with spare hardware, plus power and purchase if needed |
| Independently administered cloud HSM or KMS | Hardware protection and independent human gate. Needs Git SSH signature encoding and compatible ordinary Ed25519. Treat new keys as requiring migration. | Separates host, worker and repo. Cloud IAM, availability and billing are new dependencies. | Verify region, algorithm, import, recovery and signing API with a test key. Phone approval needs a separate UI. | Key + operations + hosting monthly, 12 times that annually. No verified quote |
| FIDO security key or mobile SSH app | Strong approval factor. OpenSSH security-key signatures have a different format. A passkey cannot directly replace the pinned SSH key. | Requires trusted display and explicit access to the right signing key. Lost phone or token requires revocation. | A mobile app would need verified SSHSIG Git support, secure custody and publication. No such app was assumed. | $0 / $0 for an existing compatible approval factor, device price or subscription unverified |
| Protected Actions + OIDC external signer | Short-lived identity for a locked workflow. Keep independent passkey verification and policy at the signer. | A compromised workflow can request credentials within its claims. Deny PR identities, branch drift and unrelated subjects. | Manage protected workflow, environment, cloud IAM and signer. Revoke federation on incident. | Public standard runners $0 / $0 plus external signer and hosting |
| Offline manual signing | Existing key on trusted offline device, manual exact-SHA review | Strong separation from online workers and Actions. Depends on operator and trusted transfer. | Keep as emergency fallback. Requires access to the signing device for each new tag. | $0 / $0 if already owned |

The selected path has no new required subscription. Verify VM capacity, tailnet eligibility for a separate node and available phone authentication before adoption. Direct vendor pricing pages were inaccessible from the development network. Paid HSM, additional Tailscale seats and hardware prices remain unverified. No paid option is required by the prototype.

### Evidence and platform limits

- GitHub documents free standard hosted runners for public repositories, tag rulesets on public Free repositories, required reviewers on public Free repositories and an option to deny self-review. A single owner cannot both initiate and approve the same protected deployment if that prohibition is enabled. This design keeps release authority at the signer. Actual repository settings and plan entitlements must be inspected during setup. [Billing](https://github.com/github/docs/blob/main/content/billing/concepts/product-billing/github-actions.md) · [Ruleset availability](https://github.com/github/docs/blob/main/data/reusables/gated-features/repo-rules.md) · [Ruleset bypass](https://github.com/github/docs/blob/main/content/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets.md) · [Environments](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/deployments-and-environments.md)
- Installation tokens expire after an hour. Repository selection and permission reduction are supported. Git over HTTPS uses Contents permission. OIDC reduces cloud credentials held by workflows. [Installation tokens](https://github.com/github/docs/blob/main/data/reusables/apps/generate-installation-access-token.md) · [Git access](https://github.com/github/docs/blob/main/content/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation.md) · [OIDC](https://github.com/github/docs/blob/main/content/actions/concepts/security/openid-connect.md)
- MDN compatibility data lists Safari 16 for the enrollment public-key export method and mirrors Safari for iOS. Check the actual iPhone, passkey provider and private HTTPS origin. A synced passkey can exist on other devices. User verification can use a device passcode. No device attestation or biometric-only policy is claimed. [WebAuthn assertions](https://github.com/w3c/webauthn/blob/main/index.bs) · [Browser compatibility](https://github.com/mdn/browser-compat-data/blob/main/api/AuthenticatorAttestationResponse.json)
- The deployed verifier accepts SSH signatures in the Git namespace with a pinned ssh-ed25519 public key. AWS exposes Edwards25519 and signing algorithm identifiers. This alone establishes neither SSH compatibility nor availability of key import or a particular region. [OpenSSH signatures](https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.sshsig) · [OpenSSH FIDO format](https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.u2f) · [AWS KMS SDK](https://github.com/aws/aws-sdk-js-v3/blob/main/clients/client-kms/src/models/enums.ts) · [Vendor pricing to check](https://aws.amazon.com/kms/pricing/)

## Threat model

| Event | Control and residual risk |
| --- | --- |
| Public repo, developer agent or Actions compromise | The independent signer reads the fixed numeric repository and owner/name, exact open PR and base, pinned CI definitions and successful push jobs. Candidate data is read from a fresh bare repository. No checkout, build or test runs on the signer. GitHub can still misreport check results or deny service. A malicious program can pass tests. The owner must review the full diff and SHA. |
| Compromised worker | No VM mounts, login credentials, shared SSH agent, signer proxy controls or signer files. Block both worker identities from reaching the guest. A compromised worker can lie about installation or harm its account. It cannot authorize a release by pairing. |
| Malicious dashboard link, iframe or replay | Use the independent bookmark. HTTPS exact host, proxy login and POST origin, restrictive CSP, challenge nonce, passkey RP hash, origin, credential, user presence and user verification are checked. Only one pending approval exists. A new review, cancellation, rejection, restart or use invalidates it. |
| Lost or compromised phone | Tailnet access alone is insufficient. A thief with passcode or synced passkey access can approve. A compromised phone can misrepresent the review. Suspend and revoke immediately. For stronger independence use a separate trusted approval device. |
| Compromised signer, guest administrator or host root | Full signing compromise is possible. The private key must be usable unattended by the signer after provisioning. Isolate the host, minimize software, protect backups, suspend, rebuild and rotate after suspected compromise. No automatic recovery from root compromise. |
| Compromised publisher | Repository Contents write is broader than single-tag creation. Constrain with rulesets and a dedicated App. An attacker may disrupt refs. Worker pin verification still applies. A previously signed release can be republished by anyone who obtained the signed object. |

## Proposal and authorization protocol

The public preparation workflow accepts a PR number and expected SHA. Its read-only summary contains the complete JSON proposal and SHA-256. The isolated service independently reconstructs the proposal from GitHub. A workflow artifact, GitHub approval, chat message or client-supplied JSON cannot trigger signing. Manual workflow dispatch requires the workflow on the default branch. Until then the independent dashboard can prepare directly using the PR number.

| Field group | Meaning |
| --- | --- |
| format, repository, repoId, pr, sha, base, tree | Format 1, fixed public repository, exact PR head and current dev/instances base, immutable Git tree. Update an outdated PR before preparing. |
| tag, channel, manifest, manifestDigest | Target tag equals manifest.version. Stable, rc or dev is derived from its syntax. SHA-256 covers the raw manifest bytes. English and Simplified Chinese notes and web/worker scope are in the manifest. |
| modules, files, dependencies, sensitive | Worker module list, every changed path and Git status relative to base, dependency-related paths and security review hints. Inspect all changes. Filename classification cannot detect every behavioral dependency. |
| ci | Exact push workflow run, attempt, job IDs and results for Ubuntu and macOS, including the native build step. The independent policy pins workflow and check/build scripts locally. Changes to those pins require separate trusted review. |
| schemaChange, minimumUpdater, rollback | Only schema 1 and web plus worker supported. Bootstrap uses the legacy updater and manual fallback. Later versions require the bootstrap and supervised recovery. Actual local backup availability appears in Lemma. |
| created, expires | Unix seconds, 15-minute proposal window. Approval expires after at most 120 seconds. Refresh after expiry. |

The signer hashes its own UTF-8 JSON serialization. A fresh review has new timestamps. Compare immutable source and manifest digests across machines. The browser signs a WebAuthn challenge derived from the operation, digest, random nonce and deadline. After signature verification the authority reconstructs all fields with the original creation time and compares hashes. Changed inputs, CI reruns, expired approval, existing unrelated tags and emergency suspension stop the operation. Git refs may move immediately after the last check. Only the approved immutable commit can be tagged.

The signed message contains the repository, bilingual notes, channel and proposal digest. Git pushes the exact annotated object to a single tag ref without force. The signer reads the tag back, compares bytes and object ID and verifies the signature with the independent pin. Stable versus prerelease is encoded in the tag and proposal. This path publishes Git tags only. It does not create a separate GitHub Releases page or upload binaries.

## One-time owner provisioning

1. Keep [Phase 7D.1](RELEASES.md) deployable separately. Rehearse with an isolated fork of the environment, fictional data and disposable keys. Review this signer revision independently. Install only the reviewed authority directory in an administrator-owned, read-only location outside any Git checkout. Omit test.mjs. Never deploy the signer through Lemma updates.
2. On the Mac, provision a dedicated, patched VM with its own kernel, disk, non-admin service identity, private home, clock synchronization and Tailscale node. Disable shared home directories, host folders, clipboard, keychain, SSH-agent forwarding, guest administration from worker accounts and host Docker sockets. Keep Mac worker accounts unprivileged. Restrict guest inbound access to the owner's iPhone via tailnet policy. Use a distinct HTTPS hostname and exact origin through a private Serve reverse proxy to the guest's loopback port 9341. Confirm the proxy overwrites the Tailscale-User-Login header. Never enable Funnel. Reject access from each worker account. If these boundaries cannot be provided, use a dedicated device.
3. Install a supported Node 22+ runtime, Git, and OpenSSH with SSHSIG support. Use a dedicated unprivileged service manager, fixed PATH, one instance, no debug logging and no arbitrary environment injection. Keep the VM and guest startup independent of both worker sessions. Rehearse restart and FileVault login behavior before travel.
4. Create a private GitHub App for publication. Select only this repository and Contents read/write plus mandatory metadata. Disable webhooks if unused. Keep the App private key in the guest with mode 600. The publisher requests a fresh installation token scoped to this repository for each push. Restrict creation of v* tags to the publisher where supported. In separate rules disallow tag deletion and replacement, and protect all branches including workflow changes against App writes. Confirm bypass behavior using test refs before trusting it. No workflow gets the publisher key. The signer uses public read APIs and may hit unauthenticated GitHub rate limits.
5. Verify the existing pinned public key fingerprint independently. If the only private copy is on the Mac, the owner must access it once. Use an approved secure transfer or a compatible isolated agent. An accessible copy in a worker account defeats isolation. Secure offline recovery first, then isolate all copies with explicit owner approval. An encrypted key needs a working unattended agent after restart. A file directly readable by the signer increases guest-compromise risk. Do not export a non-exportable key or substitute another pin. Provision the release key and GitHub App key separately.
6. Under the guest service user create ~/.lemma-authority with mode 700. Keep authority.json and secret files mode 600 outside the installed code. Use the following shape with actual values supplied locally only. The pin contains exactly the algorithm and base64 public blob with no comment.

```json
{
  "origin": "https://signer.invalid",
  "login": "OWNER_TAILNET_LOGIN",
  "appId": "GITHUB_APP_CLIENT_ID",
  "installationId": 123,
  "appKey": "/private/path/to/app-key",
  "signingKey": "/private/path/to/ssh-signing-key",
  "pin": "ssh-ed25519 PUBLIC_BLOB"
}
```

7. At the isolated guest console run `node server.mjs enroll` from the installed directory. Open the independent HTTPS bookmark on the iPhone, select Create signing passkey, and compare the entire displayed fingerprint to the local console. Enter the matching value only at that console. Stop enrollment and configure `node server.mjs serve` under the guest supervisor. Registration is an out-of-band public-key pin. The first actual approval proves possession. The prototype verifies ES256 assertions with Node crypto. Have the WebAuthn implementation and service configuration independently reviewed before entrusting a real key.
8. Verify using a disposable installation first. Confirm that the wrong tailnet user, worker origin, invalid passkey, expired proposal, missing CI and conflicting tag fail. Rehearse publication interruption and read-back with a disposable repository before connecting production credentials. Exercise actual iPhone Safari. A private host, public repository and disposable local Git destination were used as separate fixtures in development. No live App push, trusted service provisioning or production signing was performed.

## Routine iPhone operation

1. Review the open same-repository PR against dev/instances, its full SHA, diff and both green push checks. If enabled, run Prepare unsigned release review with the PR number and SHA.
2. Open the independent signer bookmark. Enter the PR number, tap Review and check the exact repository, version, channel, base, head, notes, CI run, sensitive paths, permissions and rollback. Follow the exact compare link. Recheck the SHA before approval.
3. Reject or cancel if anything differs. Otherwise tap Sign and publish and verify the passkey prompt on the expected host. Wait for the verified tag object ID. A deleted or changed proposal requires fresh review. Check history after a network interruption.
4. Open the separate paired Lemma bookmark, select Software updates and confirm the verified version on the intended account. Check health and rollback availability. Keep other accounts on their chosen channels.

## Audit and emergency recovery

The signer maintains private history.json with event time, proposal digest, SHA, tag, passkey approval, signing result, verified object ID and the signed public tag for recovery. The last 30 events appear on the phone. Suspension writes revocations.log. Back up this private directory separately. The account worker records installation and recovery in release-state. The revised supervisor and worker append minimal outcomes and revocations to release-events. Existing independently installed recovery copies need explicit refresh for the new append-only outcome records. No automatic sharing of account logs with the signer occurs. Logs are local records, not tamper-proof evidence against an administrator.

| Incident | Response |
| --- | --- |
| Emergency suspension or stolen phone | Deny the phone in tailnet policy and remove access to synced credentials. Run `node server.mjs suspend` under the signer account or stop the VM. Revoke the GitHub App installation to block further pushes. Revoke the Lemma browser separately. Suspension cannot recall an already issued signature or network request. |
| Lost passkey or signing device | Stop the service. Recover the independent key and audited state on a trusted machine. Archive the old credential, enroll again at the trusted console and verify a disposable release. Clear SUSPENDED locally only after owner review. If the private key is lost, follow pin recovery below. |
| Expired Lemma pairing | Pair again and issue a separate local update grant. The signer passkey is independent. |
| GitHub account or publisher compromise | Suspend, revoke App tokens and keys, secure GitHub and MFA, inspect refs, rulesets, workflow and audit history. Compare published objects with offline records. Reissue a narrowly scoped App key after containment. |
| Interrupted signing, publishing or restart | Pending challenges die on restart. Review again. For an interrupted push, reapprove the identical source. The journal reuses the exact signed object or verifies an already published matching ref. Stop on mismatches, changed CI or changed base. Reconcile manually against the trusted audit copy. Never replace a tag. |
| Verification failure or rollback | Stop promotion. Check signature, pin, commit, manifest and object ID independently. Follow Phase 7D.1 recovery. Use a new reviewed version for any correction. |
| VM, Mac or network unavailable | Continue ordinary local chat. Restore power, login, clock, VM, tailnet, isolated key agent and GitHub access. Test signing availability before resuming. FileVault may require local assistance. |
| Intentional rotation | Prepare a separate key, record both fingerprints and have the old trusted signer sign a rotation statement naming repository, fingerprints and activation date. Verify independently under the old pin. Back up and explicitly reprovision the worker, recovery copies, desktop pin and signer through trusted local maintenance. Test the full chain before retirement. The deployed updater has no automatic rotation channel. If the old key is lost or compromised, suspend, use offline independently authenticated local recovery and audit previously signed releases. |

## Reproducible checks

Run `LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh` from the repository root. The authority tests use Node and OpenSSH, temporary keys and a disposable bare repository. If Playwright and Chromium are already installed, run `python3 scripts/check_authority.py /path/to/chromium` with a temporary home. The browser fixture exercises English and Simplified Chinese review and registration with a virtual user-verified authenticator. The test intentionally supplies simulated GitHub responses. Live iPhone enrollment, actual GitHub App credentials, VM isolation and production release approval remain owner acceptance steps.
