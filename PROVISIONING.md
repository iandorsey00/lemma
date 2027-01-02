# Isolated guest provisioning

Use only after independent review and owner approval. Run no guest administration from a worker login. The kit does not create accounts on the Mac, download packages, apply tailnet policy, transfer keys or install host agents automatically.

## VM choice

| Choice | Support and cost | Operational tradeoff |
|---|---|---|
| **UTM with Apple Virtualization, ARM64 Linux and UEFI** | [UTM platform and Apache 2.0 license with bundled component exceptions](https://github.com/utmapp/UTM#license), [Linux and EFI implementation](https://github.com/utmapp/UTM/blob/main/Configuration/UTMAppleConfigurationBoot.swift), [utmctl](https://github.com/utmapp/UTM/blob/main/utmctl/UTMCtl.swift). Direct distribution available without a subscription. | Local graphical console without SSH, explicit guest devices, persistent disk. Requires dedicated logged-in host session and tested automation permission. |
| Direct Virtualization.framework | [Apple framework](https://developer.apple.com/documentation/virtualization), supplied by macOS under Apple's terms. | Same virtualization boundary. Maintaining a custom signed VM launcher, networking, display and shutdown handling adds work. |
| Lima VZ | [macOS VZ backend](https://github.com/lima-vm/lima/blob/master/website/content/en/docs/config/vmtype/vz.md), [Apache 2.0](https://github.com/lima-vm/lima/blob/master/LICENSE). | Useful automation. Standard SSH-based control, port forwarding and file integration add isolation work. |
| Dedicated spare ARM computer | No VM software. Hardware and OS terms vary. | Prefer if host isolation fails. Adds power, physical maintenance and a separate recovery path. |

Upstream source confirms implementation support. Apple license terms for the particular host, current binary compatibility, store pricing and available tailnet seats require owner confirmation. Use the current signed UTM direct build. Stop if the installed version cannot provide this configuration.

## Mac console

1. System Settings → Users & Groups → Add User. Create a separate standard VM operator, with a strong unique login. Give neither worker administrative access or the operator password. Keep the VM bundle on FileVault storage private to this login. No iCloud sync, shared backup, remote management or saved VM state accessible to workers.
2. From the operator login install [UTM](https://github.com/utmapp/UTM/releases) in Applications after checking provenance. Download [Debian 13 ARM64 netinst](https://www.debian.org/distrib/) and verify [signed checksums](https://www.debian.org/CD/verify). UTM → Create → Virtualize → Linux → Apple Virtualization → boot ISO with UEFI. Use 2 CPU cores, 2048 MiB RAM, 24 GiB persistent disk, one shared NAT adapter. Leave at least 32 GiB host free. No bridging, forwarded ports, directory sharing, clipboard, Rosetta, shared agents, drag/drop, USB passthrough or host sockets.
3. Install a minimal guest to its virtual disk. Use a local administrator with sudo, standard system utilities and no SSH server or desktop. Eject ISO. Boot from disk. Confirm guest has no host mounts. Lock the host session when leaving. The host FileVault boundary protects the powered-off VM. A separate guest disk passphrase would also need local unlock at restart.
4. From the trusted operator account check UTM scripting and copy the local VM UUID. Never commit it.

```zsh
/Applications/UTM.app/Contents/MacOS/utmctl list
```

5. For optional start **at operator login**, after approval replace GUEST_UUID locally in the template output. Do this only with a new label. Start the powered-off guest by loading it once. Approve Automation for UTM if macOS prompts. Test log out and login. On failure use the UTM console and investigate. No automatic retry after VM shutdown.

```zsh
mkdir -p "$HOME/Library/LaunchAgents"
agent="$HOME/Library/LaunchAgents/local.lemma.signer-guest.plist"
(set -C; sed 's/GUEST_UUID/REPLACE_WITH_UUID/' deployment/guest-start.plist > "$agent") &&
  plutil -lint "$agent" && launchctl bootstrap "gui/$(id -u)" "$agent"
```

To retire, shut down inside the guest first. Unload the template and retain the file outside LaunchAgents.

```zsh
agent="$HOME/Library/LaunchAgents/local.lemma.signer-guest.plist"
launchctl bootout "gui/$(id -u)" "$agent" && mv -n "$agent" "$HOME/"
```

## Guest console • before keys

Use the guest console throughout. Install Debian dependencies and security updates. Check NTP synchronization and no inbound services. If sshd or an unexpected listener is present, stop and resolve before continuing.

```sh
sudo apt update && sudo apt full-upgrade
sudo apt install ca-certificates curl git openssh-client python3 iproute2 systemd-timesyncd nano
timedatectl status
ss -lnt
```

Install a supported Node 24 LTS Linux ARM64 binary from [Node distributions](https://nodejs.org/dist/latest-v24.x/). Verify SHASUMS256.txt against [release keys](https://github.com/nodejs/release-keys) and the archive against that signed file. Use the exact verified filename below. Install only Node. Never overwrite another runtime.

```sh
archive='node-vREPLACE-linux-arm64.tar.xz'
grep -F "  $archive" SHASUMS256.txt | sha256sum --check - &&
  tar -xf "$archive" && test ! -e /usr/local/bin/node &&
  sudo install -m 755 "${archive%.tar.xz}/bin/node" /usr/local/bin/node
```

Follow the [official Debian Tailscale packages](https://pkgs.tailscale.com/stable/#debian-trixie) instructions for the signed apt source. Install tailscale and enable tailscaled. Use only the new guest identity. Review policy **before** enabling Serve.

### Private routing

Keep Mac Serve unchanged. Merge into a private copy of the existing tailnet policy first. Example placeholders require local substitution. The source should be the specific **untagged** owner phone's tailnet IP alias, preserving its user login header. The destination tag belongs only to the signer guest. Only the administrator may assign it.

```json
{
  "hosts": {"approval-phone": "PHONE_TAILNET_IP"},
  "tagOwners": {"tag:release-authority": ["autogroup:admin"]},
  "grants": [
    {"src": ["approval-phone"], "dst": ["tag:release-authority"], "ip": ["tcp:443"]}
  ],
  "tests": [
    {"src": "PHONE_TAILNET_IP", "accept": ["tag:release-authority:443"]},
    {"src": "HOST_TAILNET_IP", "deny": ["tag:release-authority:443"]},
    {"src": "OTHER_PHONE_TAILNET_IP", "deny": ["tag:release-authority:443"]}
  ]
}
```

Use [policy tests](https://tailscale.com/kb/1337/policy-syntax) and review the full diff. Grants and ACLs are additive. An existing broad allow can defeat this rule. Include positive regression tests for both existing worker ports. Keep an offline copy of the old policy and another admin access path. Do not replace the whole policy with this fragment. Require owner approval and passing tests before saving. Recheck aliases after device removal or address changes. Both Mac users may share the host node, so deny the entire host to the signer. Disable guest SSH, routing, exit-node use, Funnel and unrelated grants. Allow outbound DNS, time sync, Tailscale coordination and peer connectivity, GitHub HTTPS and signed package updates. Avoid broad LAN access. NAT alone does not isolate the host. Use a guest firewall if supported and verify reconnects.

```sh
sudo systemctl enable --now tailscaled
sudo tailscale up --advertise-tags=tag:release-authority --accept-routes=false --ssh=false
sudo tailscale serve --bg http://127.0.0.1:9341
sudo tailscale serve status
```

Complete sign-in privately. Confirm MagicDNS and HTTPS are enabled, only the guest's private HTTPS origin is advertised and [Serve](https://tailscale.com/kb/1312/serve) overwrites the user login header. Use a generic guest name as certificate names may appear in public transparency logs. Never use Funnel. Test access from the actual owner phone and denial from both worker sessions, another phone and off-tailnet. If the proxy rewrites Host unexpectedly or identity is missing, fix routing before proceeding. Never weaken origin checks.

### Install the separately reviewed kit

Transfer the **public kit only** as read-only installation media or fetch its exact reviewed Git commit into a fresh directory on the guest. Verify against the independently recorded SHA and inspect the installer. Keep this directory root-controlled outside both worker accounts. Run from that checkout. No candidate source is checked out by the running authority.

```sh
git rev-parse HEAD
git status --short
./setup-release-authority.sh --check
sudo ./setup-release-authority.sh --install --owner-approved
```

This installs root-owned files including LICENSE and THIRD_PARTY_NOTICES.md under /opt/lemma-authority and a disabled systemd unit, creates a nologin signer and private /var/lib/lemma-signer/.lemma-authority and /etc/lemma-authority directories. Rerun the same revision after interruption. Existing differing code stops installation. For upgrades suspend, archive state and stage a newly reviewed installation separately. Never permit a candidate to update the guest.

Create configuration once. Use the exact private HTTPS origin without trailing slash, actual proxy login, public pin algorithm and blob without comments. For practice use a placeholder App ID and positive placeholder installation number. Leave the two key paths unchanged. Avoid shell history, backups of the editor buffer and printing credentials.

```sh
state=/var/lib/lemma-signer/.lemma-authority
sudo -u lemma-signer test ! -e "$state/authority.json" &&
  sudo install -m 600 -o lemma-signer -g lemma-signer deployment/config.example "$state/authority.json"
sudo -u lemma-signer nano "$state/authority.json"
```

Enroll at the console with the guest service stopped. Open the guest bookmark in Safari, select Create signing passkey, require user verification and compare every fingerprint character on both screens. Type the matching fingerprint only at the guest prompt. Wait for confirmation then press Control-C. A mismatch means stop and investigate.

```sh
sudo ./setup-release-authority.sh --enroll --owner-approved
```

Practice with no release or App key. Reload Safari, tap Test passkey without signing, check the eligible open bridge proposal (#2), then Reject. Expect an unapproved candidate digest to be refused. Never patch the installed verifier to make this practice pass. Confirm that publication is disabled. Test access denials. Press Control-C to finish.

```sh
sudo ./setup-release-authority.sh --practice --owner-approved
```

## Production gates • separate explicit decisions

1. GitHub → Settings → Developer settings → GitHub Apps → New GitHub App. Private, owner only, no webhook, only Contents read/write and mandatory metadata. Install App → Only select repositories. Test first with a disposable App and disposable repository. In Settings → Rules → Rulesets restrict creation of v* tags to that App, separately prohibit updates and deletion without bypass, and deny App writes to branches. Test create, duplicate, replace, delete and branch denial against disposable refs. Verify the signed object independently. Use a separate test harness and no production pin. The deployed signer is intentionally fixed to Lemma. If the plan cannot enforce the boundary, keep publication disabled and use trusted offline signing.
2. After approval create a separate production App following the same steps, record its Client ID and installation number, generate its RSA private key on a trusted device. Supply those identifiers in the guest config. Keep keys off worker accounts. Transfer only through an approved encrypted offline channel controlled by the administrator. No shared directories. No App key in Actions. The service issues limited installation tokens for Contents write.
3. Prefer retaining the **existing** Ed25519 pin only if exclusive guest custody is achievable. The owner must explicitly approve moving an exportable copy after verified encrypted offline backup and removing worker access to all copies. An unattended file key is readable by the guest service. If encrypted, hardware-bound or still accessible in a worker account, stop. Use the existing trusted signer manually or plan [authorized rotation](AUTHORIZATION.md#audit-and-emergency-recovery). This kit cannot unlock passphrases or import hardware keys.
4. Only after approved secure transfer, at the guest console place each key separately at its configured path in /etc/lemma-authority, owner and group lemma-signer, mode 600. Use an exclusive new file, never overwrite. Dismount transfer media. Verify the public fingerprint independently. The start check derives the public identity locally, parses the App key, checks permissions and enrollment, and refuses suspension. It does not sign or verify live App privileges.

```sh
sudo ./setup-release-authority.sh --start --owner-approved
./setup-release-authority.sh --status
```

Confirm the private page and passkey again. systemd starts the unit at guest boot with write access limited to private state and temporary space. Three starts in five minutes bound crash retries. Console output is suppressed for the running service. Use sanitized status, systemd state and the private history. For maintenance stop the unit before guest poweroff. The wizard’s --uninstall disables and stops it while retaining code, credentials and audit history. Use [recovery](RECOVERY.md) for suspension and retirement.
