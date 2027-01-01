# Independent verification handoff

**Pairing gate** · Run the [independent storage probe and physical Safari checks](PAIRING-CHECK.md) on the proposed correction. The integration and recovery commands below pin the preceding baseline until a newly reviewed application head is coordinated with the recovery kit.

## Codex Studio

Use a disposable standard account, installed Xcode, Git, OpenSSH, Python 3.12, Node 22 and a full clone. Review both draft SHAs first. Run the following in zsh. Stop if a head differs from the owner's review. No installation, policy activation, live models, production credentials, private files or network configuration changes. Browser checks require preinstalled Python Playwright and Chromium. Replace the browser path if needed.

```zsh
(
  set -eu
  unset LOCAL_INTELLIGENCE_LIVE LEMMA_RELEASE_KEY SSH_AUTH_SOCK
  scratch=$(mktemp -d)
  git clone --no-single-branch https://github.com/iandorsey00/lemma.git "$scratch/repo"
  cd "$scratch/repo"
  app=$(git rev-parse origin/integration/0.11.0-rc.1)
  ops=$(git rev-parse origin/feature/candidate-rehearsal)
  printf 'App %s\nKit %s\n' "$app" "$ops"
  git worktree add --detach "$scratch/app" "$app"
  git worktree add --detach "$scratch/kit" "$ops"
  grep -Fx "CANDIDATE = \"$app\"" "$scratch/kit/deployment/rehearse.py"
  export HOME="$scratch/home"
  mkdir -m 700 "$HOME"
  cd "$scratch/app"
  shasum -a 256 scripts/build-mac.zsh
  LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
  python3 -IB scripts/evaluate_memory.py
  cd "$scratch/kit"
  ./setup-release-authority.sh --rehearse
  cd "$scratch/app"
  browser="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  python3 -B scripts/check_mobile.py --executable "$browser" --screens "$scratch/shots"
  python3 -B scripts/check_history.py "$browser"
  python3 -B scripts/check_software.py chromium "$browser"
)
```

Compare the build hash with [the proposed policy](RELEASE-PLAN.md). Record both SHAs, runner architecture, test counts, skipped checks and first reproducible failure without private paths or fixture keys. Require both journeys, restored scopes, disposable signer assertions, actual Mac build and bundled notices. Simulated GitHub, browser routing and heartbeat do not prove live availability.

## Physical and approval gates

- [ ] Verify first account only, intended versions, pin, backups and staged restoration. Independent operator reviews origins, artifact licenses, changed digests, exact CI and isolated authority.
- [ ] In a throwaway installation observe real launchd restart, forced health failure and verified previous version. No intentional failure on production. Check logout/login, cold boot assistance, private HTTPS renewal and network recovery.
- [ ] Exercise physical Safari, Home Screen and MacBook profiles in both languages, dark/light, long titles, search, keyboard, VoiceOver, streaming and Stop. Confirm distinct enrollment and deliberate grants. Revoke one during use. Others stay usable. No Work, private source, memory write or update access by default.
- [ ] Verify Quality, Explicit, temporary cleanup, saved chat continuation and source revocation, review classifications, document access, app identity and About. Keep advanced format off until its downgrade and capacity implications are accepted.
- [ ] Short supervised household trial with fictional input. Check pressure, cancellation, sleep and reconnect. Stop on capacity problems or unexpected sharing. Avoid heavy builds in parallel.
- [ ] Owner approves each policy, tag, publication and installation separately. First-account acceptance precedes second-account bootstrap and stable rollout. Keep all existing drafts open pending decision.
