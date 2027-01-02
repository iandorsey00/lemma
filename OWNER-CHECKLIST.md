# Phase 8B.3 · independent verification handoff

Use a clean full clone on each Mac, **no private keys available**, no production data or installation. Confirm Python 3.12, Node 22+, Git with SSH tag signing, OpenSSH, GnuPG 2.2+ and FileVault. Both operators independently compare the draft SHA supplied outside this checkout before running any scripts. No software installation, live credential inspection or release action is part of the drill.

## Both Macs · verify inputs

```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  git fetch --no-tags origin 'refs/heads/*:refs/remotes/origin/*'
  git switch --detach origin/review/household-recovery
  git rev-parse HEAD
  [[ -z "$(git status --porcelain)" ]] || exit 1
  [[ "$(git rev-parse origin/feature/release-bootstrap)" == 08a682e4c47ed8fd055b5981cba7bf962bd803c6 ]] || exit 1
  [[ "$(git rev-parse origin/fix/rc1-acceptance)" == b659840317200d9de28ffd769dde7c391c091795 ]] || exit 1
  [[ "$(git rev-parse origin/fix/rc1-recovery)" == 5dcdfa7f57d7302137ab55deebce35ad82216305 ]] || exit 1
  [[ "$(git rev-parse origin/review/release-governance)" == 4671d0f4073d0e94caa933e1b9f1140e1d450ed7 ]] || exit 1
  git diff --exit-code 4671d0f4073d0e94caa933e1b9f1140e1d450ed7 HEAD -- authority policy governance/current-only.patch scripts .github setup-release-authority.sh
)
```

## Codex Studio

> Run only fictional tests from the verified draft. Verify both database scopes, WAL, backup exclusion, rollback, notice delivery and draft protections. Do not run the real export or any install commands. Report only pass/fail, counts and public SHAs.

```zsh
(
  set -eu
  set -o pipefail
  command -v gpg
  HOME="$(mktemp -d)" python3 -Bm unittest -v test_portable test_deployment test_governance
  python3 -B governance/protection.py --preview | cmp - governance/disabled-preview.json
  ./setup-release-authority.sh --rehearse
)
```

Prepare a fictional encrypted file only. Give the owner the path and receipt for independent comparison. The owner can AirDrop just the file to the MacBook. Do not put it in a repository.

```zsh
demo=$(mktemp -d)
HOME="$demo" python3 -B test_portable.py --demo "$demo/fictional.gpg"
echo "$demo/fictional.gpg"
```

## Codex MacBook Pro

> Use only the transferred fictional file. Verify the independent receipt and restore under a fresh temporary directory. Do not run restored code. Test the disposable signer only. No real credential, tag push or application access.

For this fictional file only, enter `fictional rehearsal only` at the two password prompts. Never reuse that public string. Use a local interactive terminal.

```zsh
(
  set -eu
  command -v gpg
  read -r "demo?Received fictional.gpg absolute path: "
  read -r "receipt?Independent Studio receipt: "
  scratch=$(mktemp -d)
  python3 -IB deployment/portable.py verify "$demo" --sha256 "$receipt"
  python3 -IB deployment/portable.py restore "$demo" --sha256 "$receipt" --into "$scratch/staged"
  remote="$scratch/staged/account/Library/Application Support/Lemma/Remote"
  [[ -f "$remote/previous-ab/app/VERSION" && ! -e "$remote/trust.json" ]] || exit 1
  [[ -f "$scratch/staged/review/preferences-and-grants.json" ]] || exit 1
  HOME="$scratch" python3 -IB governance/supervised.py rehearse
  node governance/verify.mjs --live
)
```

The live command uses read-only GitHub access. Verify #2 and #16 separately against GitHub. Expect both disposable tags verified and the RC accepted only by the disposable current-only verifier. No production policy changes. Compare branch coverage in [the disabled preview](REPOSITORY-PROTECTION.md). A same-machine drill is not an independent backup. Record actual cross-Mac acceptance separately.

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

## Remaining owner decisions

- Confirm custody or require independently verified local rotation. Approve the current-only digest separately. The four historical rights attestations and MIT choice stand. The limited initial-delivery statement is pending.
- Require a real encrypted restore on the second physical Mac before production changes. Review the disposable GitHub rules trial and emergency access before any live adoption.
- Use [backup instructions](HOUSEHOLD-BACKUP.md), [supervised signing](SIGNING-READINESS.md) and [installation gates](RELEASE-GOVERNANCE.md) only after separate authorization. Keep all frozen inputs, other accounts and Phase 8C unchanged.
