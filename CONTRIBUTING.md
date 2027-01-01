# Contributing

Start from the branch under review and describe its base in a small draft PR. Check [integration dependencies](PR-INTEGRATION.md) before proposing another layer. Include expected behavior, privacy implications, tests and what you could not verify. Keep macOS, browser and both localizations consistent. Avoid changing pinned build or verification scripts without separate review.

Use fictional test accounts in fresh temporary homes, no real inference in cloud CI and no outside services. Read [AGENTS.md](AGENTS.md). Run the following from the checkout with Python 3.12 and Node 22. macOS also requires Xcode.

```sh
LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
```

Add a regression for each fix. See [browser checks](MOBILE.md) for optional Playwright tests. Review the staged diff and generated assets. Never submit a personal configuration, contact details, key, profile, model, runtime database, private screenshot or production output. Use the [security process](SECURITY.md) for sensitive reports.

Contribute only work you have rights to distribute under [MIT](LICENSE). Identify adaptations, upstream provenance and licenses in your PR. Preserve notices and update the distribution inventory and embedded copies in both languages together. Keep generated changes small enough to review. No contributor receives publication or signing rights through a PR.
