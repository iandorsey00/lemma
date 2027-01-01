#!/bin/sh
# Console only. No package manager, tailnet administration or credential creation.
set -eu
umask 077
cd "$(dirname "$0")"
action=${1:---check}
unit=lemma-authority.service
app=/opt/lemma-authority
home=/var/lib/lemma-signer
state=$home/.lemma-authority
user=lemma-signer
fail() { echo "$1" >&2; exit 1; }
need() { command -v "$1" >/dev/null || fail "Missing $1"; }
runtime() {
    for tool in git node ssh-keygen python3; do need "$tool"; done
    node -e 'process.exit(Number(process.versions.node.split(".")[0])<22?1:0)' || fail 'Need Node 22+'
    python3 -c 'import sys; sys.exit(sys.version_info<(3,10))' || fail 'Need Python 3.10+'
}
case "$action" in
--check-pin)
    need ssh-keygen
    [ "$#" = 2 ] && [ -f "$2" ] || fail 'Provide only the installed release.pub path'
    blob=$(awk 'NR==1 && $1=="ssh-ed25519" && $2~/^[A-Za-z0-9+\/=]+$/ {print $1, $2}' "$2")
    result=$(printf '%s\n' "$blob" | ssh-keygen -lf - -E sha256 2>/dev/null) || fail 'Invalid Ed25519 public pin'
    printf '%s\n' "$result" | awk '$1==256 && $NF=="(ED25519)" {print $2; ok=1} END {exit !ok}' || fail 'Wrong key type'
    exit;;
--rehearse)
    runtime
    [ ! -e "$app" ] || fail 'Never rehearse in a provisioned guest'
    temp=$(mktemp -d)
    trap 'rm -rf "$temp"' EXIT
    export HOME="$temp" PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
    unset LEMMA_RELEASE_KEY SSH_AUTH_SOCK LOCAL_INTELLIGENCE_LIVE GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
    export LEMMA_LOOPBACK_TEST=1
    sh scripts/check.sh
    python3 -B deployment/rehearse.py
    if command -v chromium >/dev/null && python3 -c 'import playwright' 2>/dev/null; then
        python3 scripts/check_authority.py "$(command -v chromium)"
        python3 scripts/check_software.py chromium "$(command -v chromium)"
    else
        echo 'Optional Chromium + Playwright unavailable. Mobile rehearsal pending.'
    fi
    exit;;
--check|--status)
    PATH="$PATH:/usr/sbin:/sbin"
    export PATH
    echo "Platform $(uname -s) $(uname -m)"
    if [ -d "$app" ]; then
        echo 'Guest code present'
        systemctl is-active "$unit" || echo 'Service offline'
        systemctl is-enabled "$unit" || echo 'Autostart disabled'
    else
        echo 'Guest service absent'
    fi
    if [ "$(uname -s)" = Darwin ]; then
        [ "$(uname -m)" = arm64 ] || fail 'Expected Apple Silicon'
        [ -x /Applications/UTM.app/Contents/MacOS/utmctl ] || echo 'Check UTM installation'
        [ "$(df -Pk . | awk 'END {print $4}')" -gt 33554432 ] || fail 'Reserve 32 GiB on the VM volume'
        echo 'Host check only. Verify available RAM, FileVault login and isolation manually.'
        exit
    fi
    runtime
    if [ "$(uname -m)" != aarch64 ]; then echo 'Development host only. Guest requires ARM64 Linux.'; exit; fi;;
--backup|--restore)
    shift
    exec python3 -IB deployment/snapshot.py "${action#--}" "$@";;
--install|--enroll|--practice|--start|--suspend|--uninstall)
    [ "$(id -u)" = 0 ] || fail 'Guest console administrator required'
    [ "${2:-}" = --owner-approved ] || fail 'Review PROVISIONING.md first. Requires --owner-approved.'
    PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
    export PATH;;
*) fail 'Use --check, --check-pin, --rehearse, --status, --install, --enroll, --practice, --start, --suspend, --backup, --restore or --uninstall';;
esac
[ "$(uname -sm)" = "Linux aarch64" ] && [ -d /run/systemd/system ] || fail 'Requires the dedicated systemd ARM64 guest'
as_user() { runuser -u "$user" -- env -i HOME="$home" PATH="$PATH" "$@"; }
case "$action" in
--suspend)
    if ! as_user /usr/local/bin/node "$app/server.mjs" suspend; then
        systemctl disable --now "$unit"
        fail 'Service disabled. Suspension record failed. Investigate before restart.'
    fi
    systemctl stop "$unit"
    exit;;
--uninstall) systemctl disable --now "$unit"; echo 'Disabled and stopped. Code and private state retained.'; exit;;
esac
runtime
for tool in tailscale systemctl runuser ss; do need "$tool"; done
[ -x /usr/local/bin/node ] && [ -x /usr/bin/ssh-keygen ] || fail 'Check fixed service executable paths'
[ "$(df -Pk /var | awk 'END {print $4}')" -gt 2097152 ] || fail 'Need 2 GiB free'
[ "$(awk '/MemTotal/ {print $2}' /proc/meminfo)" -gt 1500000 ] || fail 'Allocate 2 GiB RAM'
systemd-detect-virt --vm --quiet || fail 'Verify guest isolation'
if ! systemctl is-active --quiet "$unit"; then
    [ -z "$(ss -H -lnt 'sport = :9341')" ] || fail 'Signer port occupied'
fi
case "$action" in
--check|--status) echo 'Guest prerequisites present. Confirm isolation and private routing separately.';;
--install)
    echo 'Installing reviewed guest code and disabled unit. Existing files must match.'
    if id "$user" >/dev/null 2>&1; then
        [ "$(getent passwd "$user" | cut -d: -f6,7)" = "$home:/usr/sbin/nologin" ] &&
        [ "$(id -Gn "$user")" = "$user" ] || fail 'Service account conflict'
    else
        useradd -r -U -d "$home" -s /usr/sbin/nologin "$user"
    fi
    for dir in "$app" "$home" "$state" /etc/lemma-authority; do
        [ ! -L "$dir" ] || fail 'Unexpected linked directory'
    done
    install -d -m 755 -o root -g root "$app" "$home"
    install -d -m 700 -o "$user" -g "$user" "$state" /etc/lemma-authority
    copy() {
        if [ -e "$2" ] || [ -L "$2" ]; then
            [ ! -L "$2" ] && cmp -s "$1" "$2" || fail 'Different installation detected. Review offline.'
        else
            install -m 644 "$1" "$2.new"
            mv "$2.new" "$2"
        fi
    }
    for file in server.mjs proposal.mjs signing.mjs review.js index.html style.css; do
        copy "authority/$file" "$app/$file"
    done
    copy LICENSE "$app/LICENSE"
    copy THIRD_PARTY_NOTICES.md "$app/THIRD_PARTY_NOTICES.md"
    copy deployment/preflight.mjs "$app/preflight.mjs"
    copy "deployment/$unit" "/etc/systemd/system/$unit"
    systemctl daemon-reload
    as_user /usr/local/bin/node --check "$app/server.mjs"
    echo 'Code installed. Provision private files locally before enrollment.';;
--enroll|--practice)
    systemctl is-active --quiet "$unit" && fail 'Stop service before enrollment'
    as_user /usr/local/bin/node "$app/server.mjs" "${action#--}";;
--start)
    as_user /usr/local/bin/node "$app/preflight.mjs" serve
    systemctl enable --now "$unit"
    sleep 2
    systemctl is-active --quiet "$unit" && ss -H -lnt 'sport = :9341' | grep -q '127.0.0.1:9341' || fail 'Service failed to start'
    echo 'Loopback signer active. Confirm from the private phone bookmark.';;
esac
