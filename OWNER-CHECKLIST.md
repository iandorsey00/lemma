> **Phase 8B.5** — Follow [the heartbeat hotfix card](HEARTBEAT.md). Older release and installation steps below are historical only.

# Supervised release card · 8B.4 → 8B.5

**Hold at each unchecked gate.** The independent encrypted restore, physical Safari acceptance and real disposable recovery drill stand. Keep the verified backup available. Never expose restored data or production credentials to development tools. The [five frozen inputs](RELEASE-GOVERNANCE.md) stay open and unchanged. No application build from this kit.

1. Owner reviews the [initial delivery statement](LICENSE-REVIEW.md#only-remaining-initial-delivery-decision) and approves notice delivery for both versions. Supply the notice set before public tags and retain it independently through both updates.
2. Owner verifies sole admin, Actions settings, recovery access and credential separation. Authorize a disposable [hosted rules trial](REPOSITORY-PROTECTION.md) first, then separately authorize protection and verify effective live rules before publication. No release credentials for developers.
3. Confirm custody and independently match both public pins. Review the [bridge and candidate-only hashes](BUILD-POLICY-REVIEW.md) and approve the RC digest for supervised use only. Leave online policy untouched. Pass the checks below.
4. **Bridge only.** Review exact manifest, CI, commit and message. Follow [MacBook sign-only → separate publication consent → Studio readback](SIGNING-READINESS.md). Approve first-account phone installation separately. Follow [steps 1–4](RELEASE-GOVERNANCE.md#first-install-checklist) including local recovery provisioning and explicit RC permission. Stop until 0.7.3 is healthy with pairing intact and recovery verified.
5. **RC only.** Repeat all three release decisions with fresh evidence and a new session for #16. Follow steps 5–6. Verify 0.11.0-rc.1, then authorize the native switch and recovery refresh separately. Keep additional devices and advanced changes on hold through acceptance. Leave the second account untouched.

## Independent handoffs

Use a fresh, clean full clone of the public repository on each Mac. No private signing key available. Use FileVault, Git with SSH signing, OpenSSH, Python 3.12 recommended, Node 22+, gh with read access for live evidence and macOS 14+ with Xcode command line tools on Studio. No VM, additional account, hosting subscription or App. Stop on any failure. Report public SHAs, versions, hashes, job IDs and pass/fail only.

## Both Macs · verify inputs

```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  git fetch --no-tags origin 'refs/heads/*:refs/remotes/origin/*'
  read -r "expected?Independently supplied reviewed kit commit (40 hex): "
  [[ "$(git rev-parse origin/review/supervised-release)" == "$expected" ]] || exit 1
  git switch --detach "$expected"
  [[ "$(git rev-parse origin/review/household-recovery)" == b845916318209c4192779ed8c48a17d06e204ef4 ]] || exit 1
  [[ "$(git rev-parse origin/dev/instances)" == 46e0ba9a9db69f05a6e69171bc03fe50a3e8402c ]] || exit 1
  git rev-parse HEAD
  [[ -z "$(git status --porcelain)" ]] || exit 1
  [[ "$(git rev-parse origin/feature/release-bootstrap)" == 08a682e4c47ed8fd055b5981cba7bf962bd803c6 ]] || exit 1
  [[ "$(git rev-parse origin/fix/rc1-acceptance)" == b659840317200d9de28ffd769dde7c391c091795 ]] || exit 1
  [[ "$(git rev-parse origin/fix/rc1-recovery)" == 5dcdfa7f57d7302137ab55deebce35ad82216305 ]] || exit 1
  [[ "$(git rev-parse origin/review/release-governance)" == 4671d0f4073d0e94caa933e1b9f1140e1d450ed7 ]] || exit 1
  git diff --exit-code b845916318209c4192779ed8c48a17d06e204ef4 HEAD -- authority policy governance/current-only.patch scripts .github setup-release-authority.sh
)
```

## Codex Studio

> Verify inputs above, then run this isolated direct journey and the runtime probe. Verify the exact #16 native bundle stages with a disposable public key. No live account data, production changes, signing, publication or repeat acceptance tests. Leave installed-interpreter and pin checks to the owner.

```zsh
(
  set -eu
  export HOME=$(mktemp -d)
  unset SSH_AUTH_SOCK LOCAL_INTELLIGENCE_LIVE LEMMA_RELEASE_KEY
  python3 -IB governance/runtime_check.py
  python3 -IB deployment/rehearse.py --direct
)
```

Expect both signed fixture versions, isolated grants, downgrade and return. macOS also builds the exact RC and checks version, public pin, notices and interpreter. Local Git, simulated health and launch control exercise packaging and replacement without installing agents. The fixture pre-signs both tags before running candidate code and publishes them individually. In production wait for bridge acceptance before even signing the RC.

## Codex MacBook Pro

> Verify inputs above. Independently check frozen push evidence, negative signing and ref tests and both unsigned notice packages. Compare the five disabled rules. Report unknown settings. Never request credentials or run the owner signing session.

```zsh
(
  set -eu -o pipefail
  node governance/verify.mjs --live
  python3 -B governance/protection.py --preview | cmp - governance/disabled-preview.json
  export HOME=$(mktemp -d)
  unset SSH_AUTH_SOCK LEMMA_RELEASE_KEY
  python3 -B -m unittest test_supervised_release test_governance
  python3 -B governance/notices.py "$HOME/notices"
  shasum -a 256 "$HOME/notices/LICENSE" "$HOME/notices/THIRD_PARTY_NOTICES.md"
)
```

Run `python3 -B governance/protection.py` separately in the original shell. Its baseline comparison intentionally exits nonzero for unknown settings or changes. Review privately. Compare [notice hashes and packaging](LICENSE-REVIEW.md#inventory-and-local-packaging). The ZIPs are unsigned review materials only.

## Owner only · Studio preflight

From the trusted kit, check the worker's actual interpreter before the bridge. Run the same probe with the intended native and recovery Python. The RC pre-install suite uses SQLite DROP COLUMN (3.35+). A Terminal sqlite3 version proves nothing about Python's linked library. The earlier failure lacks an exact traceback here. A probe failure blocks that path. Select a compatible maintained interpreter under local change control and recheck before proceeding. Never skip tests or modify the frozen sources.

```zsh
workerPython=$(/usr/libexec/PlistBuddy -c 'Print :ProgramArguments:0' "$HOME/Library/LaunchAgents/local.intelligence.remote.plist") &&
"$workerPython" -IB governance/runtime_check.py &&
python3 -IB governance/runtime_check.py
```

## Owner only · native staging after RC readback

Use the clean verified kit on Studio and independently compare the public key fingerprint against both prior records before continuing. Stage outside Applications. Local ad hoc code signing checks bundle integrity. Trust comes from the verified source tag.

```zsh
(
  set -eu -o pipefail
  umask 077
  export GIT_NO_REPLACE_OBJECTS=1
  app=b659840317200d9de28ffd769dde7c391c091795
  export LEMMA_RELEASE_KEY="$HOME/Library/Application Support/Lemma/Remote/app/release.pub"
  ./setup-release-authority.sh --check-pin "$LEMMA_RELEASE_KEY"
  read -r "match?Both independent fingerprints match (type MATCH): "
  [[ "$match" == MATCH ]] || exit 1
  stage=$(mktemp -d "$HOME/lemma-stage.XXXXXXXX")
  mkdir "$stage/src"
  git archive "$app" | tar -xf - -C "$stage/src"
  export LOCAL_INTELLIGENCE_BUILD_DIR="$stage/out"
  zsh "$stage/src/scripts/build-mac.zsh"
  bundle="$stage/out/Lemma.app"
  res="$bundle/Contents/Resources"
  codesign --verify --strict "$bundle"
  cmp "$LEMMA_RELEASE_KEY" "$res/release.pub"
  for f in LICENSE THIRD_PARTY_NOTICES.md; do cmp "$stage/src/$f" "$res/$f"; done
  "$(cat "$res/python-path")" -IB governance/runtime_check.py
  plutil -p "$bundle/Contents/Info.plist" | grep CFBundle.*Version
  print -r -- "$bundle"
)
```

Require 0.11.0 build 15. Save work and quit normally. In Finder preserve 0.7.2 separately, then move the staged app into the first user's Applications folder only. Leave shared copies alone. Open that exact app and check identity, scopes, controller version, pairing and temporary defaults. With no pending jobs and separate approval, refresh the guard before any additional browser or planned downgrade.

```zsh
remote="$HOME/Library/Application Support/Lemma/Remote"
python3 -IB "$remote/app/remote_service.py" refresh-recovery &&
cmp "$remote/app/web_release.py" "$remote/Recovery/web_release.py"
```

## Stop and recover

- Uncertain publication → [read back the same object](SIGNING-READINESS.md#4--independent-studio-verification). No replacement tag.
- Failed first bridge → no supervisor. Stop the first user's job with `launchctl bootout "gui/$(id -u)/local.intelligence.remote"`. Preserve failed code separately. Verify the specific previous slot and original pin against preflight records. Restore only that verified previous app directory as Remote/app under the same owner. If already stopped verify absence first. Restart with `launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/local.intelligence.remote.plist"`. Check 0.7.1 and original access locally before reconnecting.
- Failed RC → wait for bounded automatic recovery. Verify actual version, heartbeat, chat and grants. If unresolved isolate and preserve both slots for local recovery. For planned rollback follow [the frozen single-browser and memory gates](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/RECOVERY.md#rollback). Never rewind trust, delete databases or use incompatible readers. Quit and restore the previous native bundle separately only if data is compatible.

## Studio · historical notice check

Expect **0, 0, 2 standalone files** and full embedded notices in both RC locales even through the bridge.


```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  tmp=$(mktemp -d)
  export HOME="$tmp"
  for sha in 342da1b7ff37b76c7bc63ba814ef500157e5083d 08a682e4c47ed8fd055b5981cba7bf962bd803c6 b659840317200d9de28ffd769dde7c391c091795
  do
    mkdir "$tmp/${sha:0:7}"
    git archive "$sha" | tar -xf - -C "$tmp/${sha:0:7}"
  done
  python3 -B governance/notices.py "$tmp/companion"
  for hop in '342da1b 08a682e 0' '08a682e b659840 0' 'b659840 b659840 2'
  do
    python3 -IB - "$tmp" "$hop" <<'PY'
import pathlib, sys, html
root = pathlib.Path(sys.argv[1])
old, new, expected = sys.argv[2].split()
sys.path.insert(0, str(root/old))
import web_release
stub = root/'fixture'
stub.write_bytes(b'placeholder')
dest = root/('out-' + old)
web_release.package(root/new, dest, stub, stub)
names = ('LICENSE', 'THIRD_PARTY_NOTICES.md')
found = [p for p in dest.rglob('*') if p.name in names]
assert len(found) == int(expected)
for name in names:
    assert (root/'companion'/name).read_bytes() == (root/'b659840'/name).read_bytes()
    if found:
        assert (dest/name).read_bytes() == (root/'companion'/name).read_bytes()
if new == "b659840":
    expected_text = "\n".join((root/new/name).read_text() for name in names)
    for locale in ("", "zh-Hans"):
        page = (dest/"trusted_phone"/locale/"index.html").read_text()
        block = page.split('id="licensing"', 1)[1].split("<pre>", 1)[1].split("</pre>", 1)[0]
        assert html.unescape(block) == expected_text
print(old, new, len(found), 'standalone notices')
PY
  done
)
```

Run the GET-only inventory separately. A nonzero exit requires manual comparison. Never return private settings or credentials.

```sh
python3 -B governance/protection.py
```

Report only reviewed SHAs, digest match, CI job IDs, pass/fail, counts, any unreadable setting categories and blockers. Verify notice packaging with the [local archive procedure](LICENSE-REVIEW.md). Dispose of the scratch clone and unsigned review files after inspection. No physical application retest is required for documentation alone.
