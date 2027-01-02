# Phase 8B.3 online authority gates

Use Option A only. Start from the independently pinned #17 [provisioning guide](PROVISIONING.md), [authorization protocol](AUTHORIZATION.md) and [recovery runbook](RECOVERY.md). The offline proposal is deferred. This review does not provision anything.

## What is implemented

- A console-installed ARM64 systemd service runs as lemma-signer on guest loopback port 9341. The unit restricts filesystem writes, core dumps and privileges. The wizard refuses conflicting installed copies. The guest holds separate application and Ed25519 files. A comparison with the configured public pin is only as trustworthy as the independent installed-pin comparison.
- Read-only preparation fetches public GitHub evidence and bare Git objects. It checks fixed repo ID, same-repository open PR, dev/instances ancestry, exact push jobs, build and check scripts, modules and manifest. Candidate code never runs in the signer. Inspect all file changes separately. The sensitive-path summary is heuristic. The preparation workflow in the kit is distinct from the application workflow. Do not depend on dispatch from main.
- The private dashboard shows exact commit, base, notes, checks, compare link, proposal digest and expiry. The proposal lasts 900 seconds. A user-verified passkey assertion binds one operation, digest, random challenge and at most 120 seconds. Review expiry calls for a fresh proposal. The authority rechecks before signing and pushing. **Sign and publish** is a single decision. Installation still requires independent authorization.
- The journal fsyncs and renames state, records decisions and signed object IDs and supports identical-object reconciliation. It is local mutable evidence. Export an encrypted copy and compare independently with GitHub. The service does not generate a GitHub Release page or ship notice attachments.

## Blockers and tests on the trusted host

1. Use a separate trusted operator login and UTM ARM64 Linux guest. No shared mounts, clipboard, agent forwarding, host integration, remote shell or bridge to instance storage. Use NAT and a separate Tailscale identity, private HTTPS Serve only, no Funnel. Verify default-allow grants cannot reach the signer from either application account, even via the host's shared identity. Allow only the owner's intended device and identity. Verify TLS and forwarded login, required outbound GitHub connectivity, DNS, time and renewal. The host administrator can inspect the guest. A compromised administrator or guest defeats this boundary. UTM startup at login does not unlock FileVault. Rehearse cold boot with local assistance available.
2. Create a private owner-controlled App only after approval, selected repository only. Contents read/write and mandatory metadata, no Actions write, workflows, administration, webhooks or PR permission. Public reads are unauthenticated in the service. Test rate limits and failure behavior from the guest. Use the App client ID for the JWT issuer, installation ID for token creation and numeric App ID for the creation bypass. The adapter requests a new repo-scoped installation token per push. GitHub cannot limit Contents write to one tag. Verify the exact one-ref push, actor rules and read-back in a disposable repository with an independent test App. Do not repoint the production verifier. Production App compatibility remains untested.
3. Independently compare the deployed worker public key, offline record and configured pin. The current preflight uses ssh-keygen with an empty passphrase and unattended signing reads a file. A passphrase-only, hardware-bound or unavailable private key blocks this implementation. Do not strip protection, auto-copy keys or change trust. Require an independent custody decision and compatibility review first. Store protected offline recovery for signing material separately from guest state and App rotation. The running service can read both keys. A guest compromise requires suspension and incident review, even with a passkey.
4. Practice without signing credentials. Verify the HTTPS origin using a private bookmark, compare the displayed enrollment code with the trusted VM console, confirm a fresh passkey probe and reject a bridge review. Test a second unauthorized device, timeout and reboot. One credential is pinned. A synchronized passkey can exist on more than one device. Confirm account recovery and rehearse revocation and console re-enrollment. Loss of the authenticator is not permission to bypass verification.
5. Compare the independent GitHub view to the phone before each decision. The dashboard's schema 1 refers to the release manifest, not proof that user databases remain unchanged. Back up both scopes before the RC. Check manifest hashes below on the independent machine. Proposal digests include timestamps and need not match a separate fresh proposal. The current journal retains a digest rather than a complete independently archived approval packet. Keep reviewed evidence privately.
6. Test suspension and interrupted publication in isolation. On a disconnect first check the journal and remote object with the pinned key. If identical and inputs remain current, fresh approval can reconcile. If absent verify exact source again before authorizing any retry. If inputs changed, the tag conflicts or the journal was lost, stop and investigate. Never force, retag or blindly retry. A suspension cannot recall a completed push or guarantee cancellation of an in-flight request.

| Manifest blob | SHA-256 |
|---|---|
| #2 | `613d501b6f55971fb642f3c80a2dbfd2409a67609fb279c65030673d504cbfa9` |
| #16 | `edfcd9b4dd925f673df1a3f871b76ff208b07c7541610fe20bbd0e28e225dfde` |

## Emergency stop

From the phone deny signer access in the tailnet and suspend the GitHub App installation. If credentials may be compromised revoke the App key and inspect repository refs immediately. At the trusted guest console only, after incident authorization, run the existing suspension operation.

```sh
sudo ./setup-release-authority.sh --suspend --owner-approved
systemctl is-active lemma-authority.service
```

Expect inactive. If uncertain stop the VM. Preserve private audit evidence, compare the public tag history independently, reject suspect updates and rebuild from trusted media before considering restart. Recover the original origin, policy and public pin, rotate affected credentials and rehearse restore before permitting review. The local assistant remains independent.
