# Distribution review

The owner has attested to distribution rights for the four flagged contributions, subject to third-party rights. The reviewed MIT copyright line matches the intended holder and years. Keep the underlying decision and history private. This is a provenance gate, not independent proof of title or legal advice.

The [MIT text](LICENSE) requires the copyright and permission notice in all copies or substantial portions. Ship the complete text including disclaimer. MIT does not prescribe a filename or a notice in every source file. An intact accompanying file within the same distribution can carry it. A link, issue, release description or optional second download cannot guarantee that the notice travels with each copy. The holder can exercise their own rights in their own work. That fact neither licenses other contributors' rights nor resolves downstream notice duties.

## What actually ships

| Channel | Finding and decision |
|---|---|
| Public repository, raw historical refs, automatic GitHub source archives | #2 has no LICENSE or notices. Neither a later commit nor a release attachment changes that tree. A public tag creates independently downloadable raw archives. Do not call those self-contained MIT packages. Before tagging, document an adequate independent rights basis for that exposure with the owner or counsel, or hold and replace. Check existing public historical refs too. #16 source includes both files. |
| Controlled source package | Distribute the complete outer archive from the helper below only after approval. It includes full notices alongside the unchanged bridge source zip. Never detach and redistribute the inner zip. For #16 preserve both root files. The review wrapper is outside the tag signature and never an updater input. Independently verify its source and notices before distribution. |
| Native, local builds and exports | #2's build omits notices. Include both in the same installer or archive and retain an installed copy beside the application across upgrades. #16 copies both into Resources. Inspect the final bundle, runtime libraries and installer separately. Do not change a signed bundle. |
| 0.7.1 → 0.7.3 worker | The historical fixed list copies scripts, personality and trusted_phone, with no root notice. The bridge tree itself lacks both. |
| 0.7.3 → 0.11.0-rc.1 worker | The installed bridge calls its own web_release.package using web_modules.txt and its fixed ASSETS. It discards the candidate's root notices. #16's expanded ASSETS helps only when that installer runs. Temporary Git checkouts and optional downloads are insufficient. |
| Personal supervised use and web clients | For the owner's own installations pre-position the full notice set in a persistent companion directory outside app, backups subject to rotation and swap paths. Verify it before and after each update, rollback and account restore. Deliver it also to any recipient of substantial browser code. The frozen client does not deliver an integrated license screen. Private use differs from distributing packages to others. Obtain specific clearance before relying on separate delivery to anyone else. |

**Recommendation.** Preserve both revisions for controlled owner verification. Hold unattended third-party upgrades and unaccompanied public artifacts until obligations for that exact channel are resolved. A notice beside a download does not fix raw tag consumption. If self-contained public bridge copies are required, a new reviewed source commit must include both notices, copy them into native resources, include them in a path the old packager already carries (such as trusted_phone), preserve them in its own ASSETS for the next hop, and validate browser delivery. Check legacy asset restrictions and separately address clients already running the old bridge. A bridge change alone cannot fix existing raw historical archives or every client.

Before substitution freeze a new PR head, reconsider the version if a tag exists, recheck ancestry against dev/instances and #16, re-review script hashes, manifest, CI, proposal and notice digests. Update BOOT in deployment/rehearse.py, the fixture and evidence pins here, recovery instructions and signer review. Re-run exact push checks, the actual 0.7.1 install, RC transition, downgrade and restore, pairing and physical recovery. Re-pin #16 only if its contents or reviewed base must change. Never move a published tag.

## Inventory and local packaging

Inspected the two trees, copy lists, build scripts and [candidate inventory](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/THIRD_PARTY_NOTICES.md). The 63 bridge paths and 116 candidate paths include no identified vendored runtime, model weights, private configuration tree or account database. The RC includes a fictional example, project SVG and documentation images. Review rendered pixels and metadata again at export. A filename review cannot certify absence of personal data. Never package a working directory, local plugins, logs, credentials or home directories. Check generated artifacts against an explicit inventory.

Keep Python/SQLite, Apple SDKs and system assets, Git/OpenSSH, Tailscale, Ollama and models, optional Poppler, Node and test browsers separate. Check upstream notices and model terms if packaging changes. Bundling Poppler may trigger GPL obligations. Check Xcode runtime redistribution terms. Review any redistributed UTM image, OS and signing dependencies separately. MIT grants no endorsement or trademark rights.

From a trusted full clone generate local review material in a new directory. The generator verifies both notice hashes against #16 and reads no account configuration.

```sh
review=$(mktemp -d)
python3 -B governance/notices.py "$review/notices"
unzip -l "$review/notices/bridge-review.zip"
shasum -a 256 "$review/notices/LICENSE" "$review/notices/THIRD_PARTY_NOTICES.md"
```

Expected SHA-256 values in order are `5b6145039e300d1c13d095b0cc9e4a6170d70a754f5a3d5dc94595eba6770375` and `d643f88cccf69524776491ddce88f92f65e6f519965a60efbefea2a4e9db475e`. Keep LICENSE, THIRD_PARTY_NOTICES.md and SCOPE.txt together. Record delivery per recipient and version privately.
