# Owner decisions and independent Studio handoff

[Release gates](RELEASE-GOVERNANCE.md) · [Licensing](LICENSE-REVIEW.md) · [Protection](REPOSITORY-PROTECTION.md) · [Build policy](BUILD-POLICY-REVIEW.md) · [Online signer](SIGNING-READINESS.md) · [PR disposition](PR-DISPOSITION.md)

- [x] Owner provenance attestation received. Keep the record private.
- [x] Preserve frozen commits and prior acceptance. Online VM selected. Offline path and #15 deferred.
- [ ] Decide whether raw public bootstrap exposure and both automated notice gaps are cleared for the intended audience. Hold public distribution if uncertain.
- [ ] Review restricted Settings privately, verify owner recovery and prove the four rules in a disposable personal repository. Authorize live adoption separately.
- [ ] Decide on the candidate-only digest independently. No digest approval is inferred.
- [ ] Verify custody compatibility, operator isolation, App delivery, physical passkey, emergency suspension, recovery and restart in Phase 8B.3.
- [ ] Separately authorize each tag and installation only after its gates pass. Keep the second account stable.

## Copy to Codex Local

Use a clean trusted full clone with all public branch heads, Python 3.12, Node 22+, GitHub CLI with existing read access, Git, zsh and Xcode. Compare the governance SHA against the independently supplied draft head before running its scripts. Never supply keys or use a production guest. No settings, pairing, signing or installation commands. Rehearsal uses disposable local keys.

```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  git fetch --no-tags origin 'refs/heads/*:refs/remotes/origin/*'
  git switch --detach origin/review/release-governance
  git rev-parse HEAD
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
  node governance/verify.mjs --live
  HOME="$(mktemp -d)" python3 -Bm unittest test_governance test_candidate_policy test_history_policy
  ./setup-release-authority.sh --rehearse
)
```

Run the GET-only inventory separately. A nonzero exit requires manual comparison. Never return private settings or credentials.

```sh
python3 -B governance/protection.py
python3 -B governance/protection.py --preview 123456
```

Report only reviewed SHAs, digest match, CI job IDs, pass/fail, counts, any unreadable setting categories and blockers. Verify notice packaging with the [local archive procedure](LICENSE-REVIEW.md). Dispose of the scratch clone and unsigned review files after inspection. No physical application retest is required for documentation alone.
