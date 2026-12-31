# Local model controls and bilingual evaluation

## Choosing a mode

| Mode | Initial local tag | Behavior |
|---|---|---|
| Quality · 高质量 | qwen3.5:27b | Initial default. Use for precise wording, translations and document questions. |
| Fast · 快速 | qwen3.5:9b | Prefer speed for ordinary short requests. |
| Automatic · 自动 | Either configured tag | Route locally without a classifier call. |

On the Mac use **Settings** for the new-chat default and the toolbar for the current temporary chat. In Safari use **Model** above the composer. **Use for new chats** saves one mode name in this browser's local storage. A browser that blocks storage can still change the active mode. A temporary chat has no shared preference. Clearing it returns to the device default.

Saved chats start with the creating device's default. The selector in a saved chat writes the mode on the Mac. Both clients refresh it using the same signed requests, history grants and revisions as the transcript. Remote changes require read and write grants and pass source checks. Reading does not grant control. A stale client must refresh. A choice affects subsequent turns. Retrying uses the current choice. No permissions or model weights change. Work stays local.

## Owner settings

Optionally create `~/.config/local-intelligence/models.json` in this account's private configuration directory. Keep the file owner-only (0600), use an ordinary file, and keep it outside the repository. Omitted fields retain defaults. Example with fictional local tags follows.

```json
{
  "fast": "example/small:local",
  "quality": "example/large:local",
  "fast_context": 8192,
  "quality_context": 8192
}
```

Use exact installed name:tag values from `ollama list`. Context sizes accept 4096–32768 tokens and should match the model and available memory. Initial Fast and Quality budgets are 16384 and 8192. Choose local chat models supported by Ollama's chat endpoint. A listed model may lack chat support. Inspect settings locally if validation fails. Changes apply on the next request. Preserve a separate private copy when migrating machines.

The GUI accepts only three mode names. It checks loopback /api/tags against the two configured assignments and excludes cloud names and reported remote aliases. It never installs a missing model. Explicit modes fail when unavailable. Choose an alternative yourself and retry. Protect the local Ollama service and its model definitions. Discovery cannot attest to an independently reconfigured server. CLI model flags and the foreground phone preview retain their own model choices.

Automatic prefers Quality for document retrieval, translation, precision cues, questions over 450 UTF-8 bytes, over four prior pairs or over 3500 serialized history bytes. Otherwise it prefers Fast, keeping Quality if it is the only configured model already resident. If one tag is unavailable Automatic can use the other. Residency is sampled from /api/ps and can change. The service sees no other account's conversation through routing. A shared model's residency can affect timing.

## Context, translation and reliability

The account worker remains authoritative. The selector does not expand memory or document grants. Current output constraints supersede default language and style for that turn. History and source text are untrusted data. There is no tool execution. Older completed pairs can drop out of the bounded history. The request reserves 1024 output tokens and 256 framing tokens and estimates two UTF-8 bytes per remaining token. It removes older pairs then trailing evidence if necessary, preserving the question. Oversized requests can fail. This is an estimate, not tokenizer-level enforcement.

For best translation results specify the target and use a colon or newline before the source. To preserve a specific phrase, use `Translate to English, keep "春风" unchanged: 春风已经到达。` Other supported forms include a quoted source or a request referring to the previous assistant answer. The temporary phone preview cannot resolve earlier questions.

Recognized direct translations isolate the source from profile, memory and unrelated history. Request-specific random tokens stand in for common structured identifiers, quantities, dates, URLs, addresses, paths, inline and fenced code, selected commands, Markdown markers and quoted protected phrases. Tokens must survive once in order. Formatting requests also check line positions. The worker buffers the translation, checks basic target script and common unwanted introductions, and permits one same-model retry. A failed check produces a visible failure with no rejected draft in the transcript. Other answers stream normally. Validation can increase time to first visible text.

These checks cannot establish fluency, fidelity or completeness. Unusual syntax, inflected names, nested markup, unmarked commands, legitimate mixed scripts and ambiguous directions need review. Unstructured language switches and bilingual output rely on instructions. Confirm important numbers and identifiers independently. The application does not write hidden thinking events into saved responses.

## Shared inference

Ollama already [queues work and manages residency](https://docs.ollama.com/faq). Its [official FAQ source](https://github.com/ollama/ollama/blob/main/docs/faq.mdx) describes a five-minute default and additional memory cost for parallel requests. Lemma requests three minutes of keep-alive for chat. This is a tuning hypothesis. It does not cap simultaneous models, force eviction or change daemon settings. See [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md) for tags, running models and timing fields.

The per-account saved generation lock and existing cancellation path remain. Stop cancels the active stream. Ollama can queue temporary requests, independent accounts and embeddings. Waiting and loading share one status because Ollama cannot reliably distinguish them before output. A 503 reports busy. Avoid overlapping heavy builds and model comparisons. Titles remain deterministic with no background inference. No new scheduler, shared account database or analytics service is required.

## Copyable Codex Local verification handoff

Use an isolated test account, fictional documents and an already configured local Ollama service. Leave production services, settings, account data and release infrastructure alone. Work from the reviewed feature/model-intelligence checkout. Do not install models or change Ollama settings. Stop if a model is missing.

1. Verify the revision, available tags and starting residency locally. Do not upload machine or account information.

```zsh
git rev-parse HEAD
ollama list
ollama ps
```

2. Build and run isolated tests, then list the synthetic cases without inference.

```zsh
LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
python3 -IB scripts/evaluate_models.py
```

3. Once builds finish, run the modes sequentially. This step explicitly exercises local inference. No personal prompts, memory, documents or saved chat databases are read. The evaluation uses generic identities and only the optional local model mapping. Output is JSON lines, with no source or answer text. Nonzero exit indicates a failed heuristic, inference error or interruption. Review before interpreting failures.

```zsh
python3 -IB scripts/evaluate_models.py --live --mode fast --mode quality --mode automatic --repeat 2
```

4. To review actual synthetic translations on screen, use interactive review. Do not redirect the review channel to a diagnostic log.

```zsh
python3 -IB scripts/evaluate_models.py --live --mode quality --review
```

5. Record only aggregate pass counts, retries, cancellations and timing by mode. The start field is Unix seconds. Ollama durations use nanoseconds. first_s measures first validated text at the client callback, elapsed_s includes discovery and retries. Token counts and provider timings describe the final attempt. Warm means already resident at discovery. Unknown residency stays unclassified. Successful timing medians exclude heuristic failures, so review failures alongside medians. Compare matched cases on the same machine and separate cold starts from warm results. Model timing does not measure Safari paint or network latency.
6. Check that DEMO-X742 and TEST-0194 remain exact, the requested English is natural under a Chinese default, and Mandarin output under English settings preserves meaning. Review the bilingual greeting, prior-answer translation, mixed-language output, date and weight, Markdown, command and URL. Check unsupported claims and unwanted commentary manually.
7. On two test clients switch a saved conversation between modes, stop mid-reply, reconnect and retry. Confirm the same transcript and current selection. Revoke a source and confirm the chat becomes inaccessible remotely. Verify Work isolation and temporary non-persistence. Check Activity Monitor and local residency during normal alternating use from two test accounts. Stop on sustained pressure. Record no prompt text or other-account details.

Keep Quality as the initial default until hardware, language and memory-pressure results support a change.
