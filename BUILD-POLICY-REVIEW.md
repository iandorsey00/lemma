# Native build review

Prefer [one inert addition](governance/current-only.patch) to the unmodified #17 verifier. Do not stack it with the two historical proposals. Existing build pins remain byte-for-byte intact.

| Script SHA-256 | Decision |
|---|---|
| `82b017a24433547f4e2d0a66d73142b70093e6d1840deb7417b5e920c4d094a8` | Keep existing compatibility |
| `52e56068dd98b08936f8ddc6e30e5c6436a4547df6d0044a9dbcd74f95271880` | Keep bridge |
| `6cb58159ae330ed46053d4e5dc33693224e79ec63acdff9350f25b861543adc8` | Leave intermediate history script out |
| `48be1f96def559a4e38dc46e35c2d38981e1f0e1fedc2df49eb103b7965e9626` | Candidate proposal only |

Relative to #2 the native resource list gains history.py, remote_settings.py, trusted.py, remote_chat.py, chat_contract.py and the two notice files. Review those inputs separately. A digest pins a script, not the entire source or one exclusive commit. Other proposals sharing that script must still pass all checks and independent approval.

```zsh
(
  set -eu
  set -o pipefail
  export GIT_NO_REPLACE_OBJECTS=1
  app=b659840317200d9de28ffd769dde7c391c091795
  [[ "$(git cat-file -t "$app")" == commit ]] || exit 1
  git diff 08a682e4c47ed8fd055b5981cba7bf962bd803c6 "$app" -- scripts/build-mac.zsh
  git show "${app}:scripts/build-mac.zsh" | shasum -a 256
  git apply --check governance/current-only.patch
  node governance/verify.mjs --live
)
```

Tested in a disposable bare Git repository with the actual inspect and prepareFromRefs functions. Live mode uses GitHub GETs through gh for open PR, base and exact successful push jobs. Omit --live for offline fixtures. It checks the sole byte addition, unchanged bridge inspection, current rejection and proposed RC acceptance, rejection of #5, altered build scripts and malformed manifests on both trees. Existing manifest validation checks structure and compatibility. It does not pin all valid release notes. Compare raw manifest SHA-256 independently before approval.

The long historical rehearsal still applies both old proposals to a disposable copy to exercise intermediate releases. Never provision from that copy. No activation is included. After a separate owner decision use a clean trusted #17 staging copy, independently compare the one-line change, rerun checks and record the reviewed verifier hash before provisioning. If withdrawing, suspend, restore the trusted original verifier as a unit and recheck the original rejection before resume. Do not overwrite keys, journal or pins.
