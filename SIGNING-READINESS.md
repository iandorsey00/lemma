# Phase 8B.4 · supervised MacBook signing

**Preparation only.** The owner signs locally and later makes a separate publication decision. No always-on service, VM, GitHub App or automatic signing. The iPhone installs previously authorized updates. The [disposable drill](OWNER-CHECKLIST.md) exercises the real Git SSH tag format and both receiving verification paths. It accepts no production signing parameter. Commands below describe a future owner-only session after separate approval. Never give a private key, agent socket or publication token to Codex or CI.

## Gate zero · custody

The owner reports the original public identity matches both installed pins. Matching does not prove exclusive custody. Privately review creation, access by the Studio application account, file permissions, sharing, shell history, synced folders, backups, agents, past automation and any untrusted code that could have read the key. Preserve independent public fingerprint records and an encrypted offline recovery copy separate from ordinary backups. Do not transfer or unlock the key for this review.

If compromise cannot reasonably be excluded, suspend publication and installations. Recover trusted hosts and establish a fresh protected Ed25519 identity locally. Compare the new public fingerprint on both machines out of band. Replace desktop and worker pins for every affected account under independent local approval, reconcile recovery copies and old rollback pins, and prove acceptance of the new identity and rejection of the old one in isolation. Never rely on a suspect key to bless its successor. No automatic rotation or removal here. If trusted, the owner must still approve custody, protected local access and retirement of redundant accessible copies. Keep passphrase protection. If the existing user session cannot be trusted, stop.

## 1 · prepare without credentials

Use the independently reviewed operations checkout on a clean machine. No candidate checkout, filter, submodule, hook, build or test runs on a signer. Do the disposable checks before making any key available. Keep the release key disconnected during review and GitHub authentication. Use the [frozen table](RELEASE-GOVERNANCE.md). For each release select only one tag and repeat the complete procedure.

```zsh
node governance/verify.mjs --live
git ls-remote --refs https://github.com/iandorsey00/lemma.git 'refs/tags/v*'
```

Check both commands succeeded. The live review uses gh read access, pinned objects and a disposable verifier copy. It never changes active policy. Compare the exact open PR, dev base, ancestry, Linux and macOS push jobs, diff, manifest digest, bilingual notes, version, channel, build digest and notice delivery to independent evidence. A passing proposed-policy test cannot authorize the RC. Require separate written acceptance of the **current-only** pin and the exact manifest before proceeding. No historical intermediate pin. Stop on changed evidence or existing target. Recheck within 15 minutes and immediately before publication. Keep a private journal with time, identities of inputs, CI runs, approval, tag object ID and outcome. Timestamps change between preparations.

## 2 · owner decision to sign only

Example selection is the bridge. For the RC use exactly the #16 row's SHA and v0.11.0-rc.1 only after supervised bridge acceptance. Do this in a trusted shell without shared agents, shell tracing, external Git settings or credential helpers. Use absolute paths and a fresh dedicated zsh session for each tag. The bare repository must be created locally and remain under sole operator control.

```zsh
set -eu -o pipefail
umask 077
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_NO_REPLACE_OBJECTS=1
unset GIT_DIR GIT_WORK_TREE GIT_CONFIG_COUNT SSH_AUTH_SOCK
tag=v0.7.3
sha=08a682e4c47ed8fd055b5981cba7bf962bd803c6
case "${tag}/${sha}" in
  v0.7.3/08a682e4c47ed8fd055b5981cba7bf962bd803c6|v0.11.0-rc.1/b659840317200d9de28ffd769dde7c391c091795) ;;
  *) echo "Unexpected release" >&2; exit 1 ;;
esac
session=$(mktemp -d "$HOME/lemma-review.XXXXXXXX")
repo="$session/review.git"
git init --bare "$repo"
git -C "$repo" -c core.hooksPath=/dev/null fetch --no-tags --no-recurse-submodules https://github.com/iandorsey00/lemma.git "$sha"
[[ "$(git -C "$repo" rev-parse FETCH_HEAD)" == "$sha" ]] || exit 1
python3 -IB governance/supervised.py message "$tag" > "$session/message"
cat "$session/message"
```

Stop on any error. Compare fetched SHA and all message lines against the reviewed row. Disconnect networking. Close all development agents, browser automation and restored data. Do not mount a backup during signing. Only after explicit sign-only consent, use the independently approved protected key locally. This step uses Git and OpenSSH alone. Never export or paste the key contents.

```zsh
read -r "keyfile?Local signing key path: "
[[ -s "$session/message" && "$keyfile" == /* && -f "$keyfile" ]] || exit 1
GIT_COMMITTER_NAME=Lemma GIT_COMMITTER_EMAIL=release@example.invalid git -C "$repo" -c core.hooksPath=/dev/null -c gpg.format=ssh -c user.signingkey="$keyfile" tag -s --cleanup=verbatim -F "$session/message" "$tag" "$sha"
unset keyfile
```

Lock and disconnect the key **before** running verification tools or going online. Preserve this exact local object through any interruption. Never overwrite a local tag. Use an independently trusted public pin.

```zsh
read -r "pin?Absolute path to trusted public pin: "
oid=$(git -C "$repo" rev-parse "refs/tags/$tag")
echo "$oid"
python3 -IB governance/supervised.py check-local "$repo" "$tag" "$oid" "$pin"
```

Record the ID before proceeding. A failed check ends the session. The verifier checks the exact message and the deployed signature parser, including the Git SSH namespace. No release is pushed by these commands.

## 3 · separate owner decision to publish

Recheck current CI and open PRs, exact message, custody status, local verification, repository rules and tag absence. Confirm the owner explicitly authorizes that object ID and destination. Use a short-lived owner credential through a trusted interactive prompt. Never include credentials in a URL or arguments. Only then push one immutable object without force, wildcard, automatic tag following or branch updates.

```zsh
python3 -IB governance/supervised.py check-local "$repo" "$tag" "$oid" "$pin" &&
remote=$(git ls-remote --refs https://github.com/iandorsey00/lemma.git "refs/tags/$tag") &&
[[ -z "$remote" ]] &&
git -C "$repo" -c core.hooksPath=/dev/null push --no-follow-tags https://github.com/iandorsey00/lemma.git "${oid}:refs/tags/${tag}"
```

## 4 · independent Studio verification

Use a fresh trusted kit, the independently conveyed object ID and Studio's own verified **public** pin. The readback fetches only the named tag into a fresh bare repository. It never trusts a pin from the tag.

```zsh
read -r "tag?Approved tag: "
read -r "oid?Recorded tag object ID: "
read -r "pin?Absolute trusted public pin path: "
python3 -IB governance/supervised.py readback "$tag" "$oid" "$pin"
```

If a push disconnects, inspect the exact remote ref first. A successful readback closes the journal without another push. A confirmed absent ref requires renewed approval of the same preserved object after fresh checks. If unreachable, wait. If different, invalid or local evidence is missing, freeze releases, revoke publication access and investigate. Never force, delete, recreate or silently re-sign. Revoke temporary GitHub access after use. Signed tags do not create notice attachments. Apply the separate distribution procedure.
