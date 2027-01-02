# Owner decision pending • native build policy

This proposal is inert. Neither checkout, PR approval, wizard installation nor a passing rehearsal authorizes production adoption. The rehearsal can patch a disposable source copy. The production signer still rejects the new digest.

Review the history-only diff from application base 1b264a0 to the exact #5 revision in a trusted full clone. Repeat after any integration changes.

```sh
git diff 1b264a0 42de9e268ebbe8aaf4465e664d5396dd5e583580 -- scripts/build-mac.zsh
git show 42de9e268ebbe8aaf4465e664d5396dd5e583580:scripts/build-mac.zsh | shasum -a 256
git apply --check policy/history-build.patch
```

Expected change adds only history.py to the existing native resources copy. Require SHA-256 `6cb58159ae330ed46053d4e5dc33693224e79ec63acdff9350f25b861543adc8`. Review the bundled module and CI evidence separately. The digest covers the build script alone. It does not attest to imported code.

Only after the owner independently approves this exact addition, record the decision and digest offline. In a separate clean trusted provisioning checkout apply the reviewed patch with `git apply policy/history-build.patch`. Verify the diff preserves both earlier hashes and all other checks. Use the reviewed policy for both proposal preparation and guest provisioning. Keep an already installed guest suspended during a separately reviewed code replacement. The wizard refuses conflicting installed files. Do not overwrite state, keys or pins. To withdraw approval suspend signing and restore the previously reviewed code. Every release still requires independent passkey approval, verified CI and separate installation consent.

## 0.11 candidate notice copies · separate owner decision

The second inert diff [license-build.patch](license-build.patch) follows the history proposal and adds exactly one SHA-256 digest, `48be1f96def559a4e38dc46e35c2d38981e1f0e1fedc2df49eb103b7965e9626`. The corresponding build change copies LICENSE and THIRD_PARTY_NOTICES.md into Resources. No other build action changes from #12. Confirm manually in a full development clone.

```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  app=$(sed -n 's/^CANDIDATE = "\(.*\)"/\1/p' deployment/rehearse.py)
  if [[ "$app" != b659840317200d9de28ffd769dde7c391c091795 ]] ||
     [[ "$(git cat-file -t "$app")" != commit ]]; then
    print -u2 "Stop. Missing or unexpected candidate commit."
    exit 1
  fi
  git diff 34c119cca6354647cfeab062e6d3ccf80cbc2794 "$app" -- scripts/build-mac.zsh
  git show "${app}:scripts/build-mac.zsh" | shasum -a 256
)
```

Stop on any command failure or digest mismatch. Keep the braces because zsh can interpret a colon after an unbraced variable as a modifier.

```sh
HOME="$(mktemp -d)" python3 -Bm unittest test_history_policy test_candidate_policy
```

The tests apply both proposals to disposable files only and reconstruct each expected build from the older baseline. The checked-in verifier retains the original list. Reject unreviewed changes. This proposal assumes separate consent for the historical addition. If the owner declines that pin, prepare and test an independent single-pin change against the original policy before using the signer. Historical support is useful for rehearsal and does not require historical production tags. See the [candidate approval gates](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/RELEASE-PLAN.md).

[Supervised offline signing](OFFLINE-SIGNING.md) is a separate proposal pending approval.
