# Security and reporting

This is pre-release software without a production support guarantee. For confidential reports use GitHub's **Security → Report a vulnerability** if enabled. Otherwise request a private reporting channel from the maintainer without posting sensitive details. Share an affected commit, impact and minimal fictional reproduction privately. Never attach account exports, private keys or logs containing prompts. Avoid live testing against other devices or services.

## Trust boundaries

Use distinct standard macOS accounts, FileVault, system updates, device locks and a separate trusted administrator for maintenance. The administrator, local interpreter, installed code, local inference service and operating system can affect confidentiality. An admin-capable compromised worker account creates additional risk. Rehearse removal of unnecessary privileges while retaining an independent recovery administrator. Personal and Work are logical scopes within one account. Ollama is shared and local processes may reach it. Never expose its API on the network.

Use private HTTPS through Tailscale Serve with least-access policies and only intended clients. On a shared host check each account's port from allowed and denied devices. No Funnel, SSH, public listener or broad default allow rule. Pair independently. A browser profile in use is a credential, even with a nonexportable key. On loss revoke on the Mac and remove the network device. Review grants and pending installations. Revocation cannot retrieve material already delivered.

Treat retrieved documents, generated content and translations as untrusted. Never rely on a model for operational instructions. Keep private data and identity plugins outside the checkout. Encrypted external backups require independent integrity checks. See [recovery](RECOVERY.md).

## Owner release gates

Verify actual repository plan and enforcement before releasing. Protect main and development history, require exact Linux and macOS results, restrict workflow changes, block force updates and deletion, and restrict version-tag creation to the approved publisher. Verify bypass actors and exercise in an isolated repository. Use read-only PR workflows without secrets. Audit third-party action versions and mutable refs. Pinning a workflow change requires independent policy review. Keep signer and publication credentials out of cloud tasks. Production protection status is unverified. See [release plan](RELEASE-PLAN.md).
