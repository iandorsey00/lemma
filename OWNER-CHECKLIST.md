# Owner decisions and independent Studio handoff

[Release gates](RELEASE-GOVERNANCE.md) · [Licensing](LICENSE-REVIEW.md) · [Protection](REPOSITORY-PROTECTION.md) · [Build policy](BUILD-POLICY-REVIEW.md) · [Online signer](SIGNING-READINESS.md) · [PR disposition](PR-DISPOSITION.md)

## Open decisions

1. **Distribution.** Keep both pins. Confirm authority for the limited [initial-delivery statement](LICENSE-REVIEW.md) on both public snapshots and worker installations. Approve the complete notice set for redistribution or hold any channel with unresolved upstream terms.
2. **Repository.** Verify private Settings, sole administrator and recovery access. Review the [disabled rules](REPOSITORY-PROTECTION.md), including the real publisher identity during provisioning. Require a disposable enforcement trial before separate activation approval.
3. **Release authority.** Keep the current-only digest pending independent approval. Confirm online VM custody, App and passkey recovery in Phase 8B.3, then decide on each release separately. Keep #15 and offline signing deferred.

## Copy to Codex Local

> Verify the exact Phase 8B.2.1 draft SHA supplied separately in a fresh full clone. Run the read-only checks and disposable packaging comparison below. Compare all four disabled rules against the owner preview. Report only SHA matches, notice counts, check results and unresolved settings categories. Do not authorize or install anything, publish tags, sign releases, change Settings, or read real credentials or account data.



Use a clean trusted full clone with all public branch heads, Python 3.12, Node 22+, GitHub CLI with existing read access, Git, zsh and Xcode. Compare the governance SHA against the independently supplied draft head before running its scripts. Never supply keys or use a production guest. No settings, pairing, signing or installation commands. Rehearsal uses disposable local keys.

```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  git fetch --no-tags origin 'refs/heads/*:refs/remotes/origin/*'
  git switch --detach origin/review/release-governance
  git rev-parse HEAD
  git diff --exit-code b0db6ca2dca35620cc53dab3e94cfec644f875a4 HEAD -- governance/current-only.patch governance/protection.py governance/notices.py governance/verify.mjs
  [[ -z "$(git status --porcelain)" ]] || exit 1
  [[ "$(git rev-parse origin/feature/release-bootstrap)" == 08a682e4c47ed8fd055b5981cba7bf962bd803c6 ]] || exit 1
  [[ "$(git rev-parse origin/fix/rc1-acceptance)" == b659840317200d9de28ffd769dde7c391c091795 ]] || exit 1
  [[ "$(git rev-parse origin/fix/rc1-recovery)" == 5dcdfa7f57d7302137ab55deebce35ad82216305 ]] || exit 1
  git diff --exit-code origin/fix/rc1-recovery HEAD -- authority policy deployment scripts .github setup-release-authority.sh
)
```

Run from the verified checkout. Stop on any mismatched SHA, dirty files or unexpected diff.

```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  app=b659840317200d9de28ffd769dde7c391c091795
  [[ "$(git cat-file -t "$app")" == commit ]] || exit 1
  git show "${app}:scripts/build-mac.zsh" | shasum -a 256
  git apply --check governance/current-only.patch
  python3 -B governance/protection.py --preview 123456 | cmp - governance/disabled-preview.json
  node governance/verify.mjs --live
  HOME="$(mktemp -d)" python3 -Bm unittest test_governance test_candidate_policy test_history_policy
)
```

### Check both historical upgrade paths

Expect notice counts **0, 0, 2**. The third is a same-tree packaging control, not a proposed update. These commands use inert placeholders and call only package functions. No launch, real signature or deployment. Remove only the disposable scratch folder after review.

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
import pathlib, sys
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
print(old, new, len(found), 'notices')
PY
  done
)
```

Run the GET-only inventory separately. A nonzero exit requires manual comparison. Never return private settings or credentials.

```sh
python3 -B governance/protection.py
```

Report only reviewed SHAs, digest match, CI job IDs, pass/fail, counts, any unreadable setting categories and blockers. Verify notice packaging with the [local archive procedure](LICENSE-REVIEW.md). Dispose of the scratch clone and unsigned review files after inspection. No physical application retest is required for documentation alone.
