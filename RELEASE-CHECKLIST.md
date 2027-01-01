# Independent verification handoff

## Codex Studio

Use a disposable standard account, installed Xcode, Git, OpenSSH, Python 3.12, Node 22 and a full clone. Review both draft SHAs first. Run the following in zsh. Stop if a head differs from the owner's review. No installation, policy activation, live models, production credentials, private files or network configuration changes. Browser checks require preinstalled Python Playwright and Chromium. Replace the browser path if needed.

```zsh
(
  set -eu
  unset LOCAL_INTELLIGENCE_LIVE LEMMA_RELEASE_KEY SSH_AUTH_SOCK
  scratch=$(mktemp -d)
  git clone --no-single-branch https://github.com/iandorsey00/lemma.git "$scratch/repo"
  cd "$scratch/repo"
  app=$(git rev-parse origin/fix/rc1-acceptance)
  ops=$(git rev-parse origin/fix/rc1-recovery)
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
  python3 -B scripts/check_pairing.py --executable "$browser"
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

## Focused physical retest for the RC correction

Owner-reported physical trial across the server Mac, laptop and iPhone passed Safari and Home Screen restart persistence, independent enrollment, permission changes in both directions, single-device revocation and continued access by the other device. Safari and Home Screen had distinct credentials. The exact app source and served assets were not supplied. Record this as device evidence only. Do not attribute the trial to #13, #15 or this revision without an independently matching record.

[Playwright WebKit 2413 on hosted ARM64 macOS](https://github.com/iandorsey00/lemma/actions/runs/53190231909/job/164719450373) stalled at the key write in both persistent and temporary profiles, on the page and in workers. The simulated Mac saw zero challenges, zero pairing attempts and an unchanged registry. Linux WebKit and Chromium passed. The nonpersistent embedded WebKit result and ordinary Safari have different host and storage lifetimes. A private session need not retain keys after close. A blocked browser process may also stop JavaScript timers. The #15 worker did not cure that condition. Keep it and the [standalone diagnostic](https://github.com/iandorsey00/lemma/blob/8cd5ae2/scripts/pairing-probe.html) separate. Revisit isolation if supported clients reproduce a hang.

1. Use a disposable private instance. Match the full reviewed SHA to the staged worker COMMIT and compare the three files below with the reviewed checkout. Verify the served origin and fresh page, including Home Screen. Do not rely on the shared RC version string. Record hashes, OS, browser mode, outcome and stage only.

```zsh
(
  set -eu
  app="$HOME/Library/Application Support/Lemma/Remote/app"
  test "$(cat "$app/COMMIT")" = "$(git rev-parse HEAD)"
  for asset in app.js index.html zh-Hans/index.html; do
    cmp "trusted_phone/$asset" "$app/trusted_phone/$asset"
  done
  git rev-parse HEAD
)
```

2. With a known primary and one new browser, verify **Check this browser** after interrupting a disposable enrollment response, then reload and restart. Expect one registration and no inherited permissions. Check Safari and Home Screen separately. Stop on any stall, duplicate, lost key or grant mismatch. Never clear an actual profile to test recovery.
3. With history open, switch away, create or rename a fictional chat on the Mac and return. Check normal, filtered and archived results, rapid close/reopen, reconnect, revocation while hidden and regrant. Verify the other browser retains its own rights. Repeat in English and Chinese. The earlier temporary visibility discrepancy resolved on reopening with successful authorization and list requests. Its cause is unknown. The synthetic tests cover delayed close events and stale local grants, without attributing the incident to either.
4. Check the license text before pairing, in Settings and native About. Confirm a planned single-browser downgrade is unavailable with additional records, an active invitation, data grants or outdated recovery code. Clean up with the current controller, then use the isolated rollback drill. Automatic failure recovery must still work.
