# Distribution decision for the frozen releases

**Keep #2 and #16 unchanged.** No identified third-party requirement currently compels a rebuild. Use a single notice set for both versions. Keep the owner's provenance record private. The owner has attested to rights to distribute under MIT, subject to third-party obligations. That attestation alone does not establish ownership of every right or authority to waive another party's terms. This is an engineering assessment, not a legal opinion.

## Whose permission is needed?

- The owner can use, copy and distribute material they control under their own rights. They need not obtain an MIT license from themselves. For material they can license directly, they can expressly permit the initial GitHub delivery, recipient download, local installation, backup and restoration even when an old installer omits notice files. Make that limited decision explicit before public tagging. Do not infer this authority from commit authorship.
- For material used under someone else's grant, satisfy that grant on each affected path or obtain separate permission. If a third-party notice must accompany a copy, a release page or optional download alone is insufficient. A different account or paired browser can be a different recipient. Apply the same check to substantial delivered client code.
- Anyone relying on [MIT](LICENSE) must include the copyright and permission notice with copies or substantial portions. Carry the whole text including disclaimer. An accompanying file in the same distributed package can do that. Keep applicable upstream notices too. Public visibility is not a blanket license. The limited initial-delivery permission below does not remove downstream obligations.

## Only remaining initial-delivery decision

The four historical provenance attestations are confirmed. No repeat attestation is requested.

Confirm that all material in the notice-free paths is directly licensable for that delivery or already satisfies its upstream terms. If confirmed, approve a release statement covering the two exact [pinned commits](RELEASE-GOVERNANCE.md). Make the statement and full notice set publicly available together before opening distribution. Include the full MIT text in the accompanying release documentation. Keep the private evidence separate. This proposed text is **not in effect**.

> For the parts of Lemma v0.7.3 and v0.11.0-rc.1 that I control, I allow delivery through the official GitHub repository and updater. People may download, install, use, back up and restore these versions even where older packaging leaves out notice files. Anyone sharing copies or substantial portions under MIT must include the copyright and permission notice. Third-party terms still apply.

If rights are uncertain, pause only the affected channel and seek clarification or permission. A public tag exposes a source snapshot even if the intended installation is private. There is no private audience switch for that tag. No permission here authorizes signing or publication.

## Delivery evidence and disposition

| Path | Verified behavior | Release treatment |
|---|---|---|
| GitHub source | Both GitHub [archive formats](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives) fetched by #2 commit matched all 63 blobs and omitted both files. The #16 ZIP matched all 116 blobs and included both. No release tag was needed. | Use the direct-delivery decision above for the raw bridge snapshot. Identify it as historical. Point redistributors to the complete notice-bearing outer archive. A later license commit, tag message or attachment cannot change a snapshot. |
| 0.7.1 → 0.7.3 worker | The installed 342da1b packager copies its fixed file list and trusted_phone. No notice survives. | Before the first supervised upgrade give each recipient the common notice set and retain it in a persistent companion folder outside the worker, staging and rollback trees. Confirm both hashes below. |
| 0.7.3 → 0.11.0-rc.1 worker | The installed bridge omits standalone notice files but copies both phone HTML pages with the full MIT text and third-party notices embedded. The RC packager also copies both standalone files. | Retain the same companion folder across both upgrades, rollback and restore. Check it after each. Never rely on a temporary checkout. Keep the companion with the older bridge. Preserve embedded notices when redistributing the RC. A downstream operator relying on MIT must supply notices as part of their distribution. |
| Native Mac | Both local updater builds invoke the target build script. #2 omits both files. #16 copies both into Contents/Resources before ad hoc signing. This is script inspection, not binary acceptance. | Prefer distributing source for local builds. If supplying #2 binaries, package the intact app and notices together and install the notices beside the app. Keep #16 resources intact. Inspect final runtime libraries, signing, notarization and machine-specific python-path before external binary distribution. Never patch an already signed bundle. |

For the controlled source archive, retain the outer package and verify the inner tree against #2. The existing helper makes an **unsigned review artifact**. It is outside the tag signature and is never updater input. Release packaging and approval are separate. For unattended third-party redistribution, an independently delivered optional link cannot guarantee compliance. If direct rights are unavailable, require an inseparable notice-bearing package or withhold that route.

## When a replacement would be justified

Only reconsider if a binding term requires in-copy delivery that the selected method cannot meet, or the owner mandates self-contained raw archives or installations. Obtain permission or narrow distribution first. Rebuilding cannot repair already accessible historical snapshots.

- A self-contained bridge source archive needs a new commit with the notices. For the 0.7.1 worker include them in the already copied trusted_phone tree without adding public routes. For the next hop the replacement bridge must copy the RC's root notices in ASSETS. Already installed original bridges still require a separate remedy.
- A self-contained native bridge additionally changes scripts/build-mac.zsh and its policy digest. Re-review that digest independently. A root-only notice addition does not itself change the build hash.
- Before any change review a new PR SHA and ancestry, manifest and version, frozen BOOT references, fixture, documentation and signer evidence. Re-run push CI, real historical packaging, both upgrades, downgrade, recovery, pairing and physical checks. Leave #16 pinned unless its tree or reviewed base changes. Never move a published tag.

## Inventory and local packaging

Inspected the two trees, copy lists, build scripts and [candidate inventory](https://github.com/iandorsey00/lemma/blob/b659840317200d9de28ffd769dde7c391c091795/THIRD_PARTY_NOTICES.md). The 63 bridge paths and 116 candidate paths include no identified vendored runtime, model weights, private configuration tree or account database. The RC includes a fictional example, project SVG and documentation images. Review rendered pixels and metadata again at export. A filename review cannot certify absence of personal data. Never package a working directory, local plugins, logs, credentials or home directories. Check generated artifacts against an explicit inventory.

Keep Python/SQLite, Apple SDKs and system assets, Git/OpenSSH, Tailscale, Ollama and models, optional Poppler, Node and test browsers separate. Check upstream notices and model terms if packaging changes. Bundling Poppler may trigger GPL obligations. Check Xcode runtime redistribution terms. Review any redistributed UTM image, OS and signing dependencies separately. MIT grants no endorsement or trademark rights.

From a trusted full clone generate local review material in a new directory. The generator verifies both notice hashes against #16 and reads no account configuration.

```sh
review=$(mktemp -d)
python3 -B governance/notices.py "$review/notices"
unzip -l "$review/notices/bridge-review.zip"
unzip -l "$review/notices/candidate-review.zip"
shasum -a 256 "$review/notices/LICENSE" "$review/notices/THIRD_PARTY_NOTICES.md"
```

Expected SHA-256 values in order are `5b6145039e300d1c13d095b0cc9e4a6170d70a754f5a3d5dc94595eba6770375` and `d643f88cccf69524776491ddce88f92f65e6f519965a60efbefea2a4e9db475e`. Keep LICENSE, THIRD_PARTY_NOTICES.md and SCOPE.txt together. Record delivery per recipient and version privately.
