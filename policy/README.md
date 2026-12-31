# Owner decision pending • native build policy

This proposal is inert. Neither checkout, PR approval, wizard installation nor a passing rehearsal authorizes production adoption. The rehearsal can patch a disposable source copy. The production signer still rejects the new digest.

Review the diff from application base 1b264a0 to the exact candidate in a trusted full clone. Repeat after any integration changes.

```sh
git diff 1b264a0 92fb3be -- scripts/build-mac.zsh
git show 92fb3be:scripts/build-mac.zsh | shasum -a 256
git apply --check policy/history-build.patch
```

Expected change adds only history.py to the existing native resources copy. Require SHA-256 `6cb58159ae330ed46053d4e5dc33693224e79ec63acdff9350f25b861543adc8`. Review the bundled module and CI evidence separately. The digest covers the build script alone. It does not attest to imported code.

Only after the owner independently approves this exact addition, record the decision and digest offline. In a separate clean trusted provisioning checkout apply the reviewed patch with `git apply policy/history-build.patch`. Verify the diff preserves both earlier hashes and all other checks. Use the reviewed policy for both proposal preparation and guest provisioning. Keep an already installed guest suspended during a separately reviewed code replacement. The wizard refuses conflicting installed files. Do not overwrite state, keys or pins. To withdraw approval suspend signing and restore the previously reviewed code. Every release still requires independent passkey approval, verified CI and separate installation consent.
