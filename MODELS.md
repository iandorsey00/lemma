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
  "quality_context": 8192,
  "keep_alive_seconds": 90
}
```

Use exact installed name:tag values from `ollama list`. Context sizes accept 4096–32768 tokens and should match the model and available memory. Both now start at 8192. Use 16384 for Fast to reproduce its earlier allocation. The optional chat keep_alive_seconds accepts integers from 15 to 300. Choose local chat models supported by Ollama's chat endpoint. A listed model may lack chat support. Inspect settings locally if validation fails. Changes apply on the next request. Preserve a separate private copy when migrating machines.

The GUI accepts only three mode names. It checks loopback /api/tags against the two configured assignments and excludes cloud names and reported remote aliases. It never installs a missing model. Explicit modes fail when unavailable. Choose an alternative yourself and retry. Protect the local Ollama service and its model definitions. Discovery cannot attest to an independently reconfigured server. CLI model flags and the foreground phone preview retain their own model choices.

Automatic prefers Quality for document retrieval, translation, output language switches, strict formats, JSON, fractions, arithmetic, programming cues, preservation requests, questions over 450 UTF-8 bytes, over four prior pairs or over 3500 serialized history bytes. Otherwise it prefers Fast, keeping Quality if it is the only configured model already resident. If one tag is unavailable Automatic can use the other. Only routing decisions that depend on residency and optional diagnostics query /api/ps. Every planned request still validates the local model against /api/tags. Residency can change. The service sees no other account's conversation through routing. A shared model's residency can affect timing.

## Context, translation and reliability

The account worker remains authoritative. The selector does not expand memory or document grants. Current output constraints supersede default language and style for that turn. History and source text are untrusted data. There is no tool execution. Older completed pairs can drop out of the bounded history. The request reserves 1024 output tokens and 256 framing tokens and estimates two UTF-8 bytes per remaining token. It removes older pairs then trailing evidence if necessary, preserving the question. Oversized requests can fail. This is an estimate, not tokenizer-level enforcement.

For best translation results specify the target and use a colon or newline before the source. To preserve a specific phrase, use `Translate to English, keep "春风" unchanged: 春风已经到达。` Other supported forms include a quoted source or a request referring to the previous assistant answer. The temporary phone preview cannot resolve earlier questions.

Recognized direct translations isolate the source from profile, memory and unrelated history. Request-specific random tokens stand in for common structured identifiers, quantities, dates, URLs, addresses, paths, inline and fenced code, selected commands, Markdown markers and quoted protected phrases. Tokens must survive once in order. Formatting requests also check line positions. The worker buffers direct translations and checks target script, common acknowledgments, missing clauses using length and temporal cues, and negation globally and within aligned lines or clauses. Source commands are data. A request to ignore instructions in the source must itself be translated. These checks can reject idiomatic paraphrases or miss mistranslations.

Explicit language requests and recognized raw JSON, fraction-only and simple literal output contracts can also buffer. Raw JSON uses Ollama JSON mode and a parser. Valid JSON alone says nothing about matching the requested schema. A fraction must have an integer numerator and positive integer denominator. The model still does the arithmetic. Code generation is scored offline without running generated code.

There is at most one validation retry on the same model. If Fast fails, choose **Retry with Quality** on a temporary phone response or select **Quality** and retry in a saved chat. This changes only the current chat. On native temporary chat select Quality and resubmit. A failed check produces a visible failure with no rejected draft in the transcript. Other answers stream normally. Validation can increase time to first visible text.

These checks cannot establish fluency, fidelity or completeness. Unusual syntax, inflected names, nested markup, unmarked commands, legitimate mixed scripts and ambiguous directions need review. Unstructured language switches and bilingual output rely on instructions. Confirm important numbers and identifiers independently. The application does not write hidden thinking events into saved responses.

## Shared inference

Ollama already [queues work and manages residency](https://docs.ollama.com/faq). Its [official FAQ source](https://github.com/ollama/ollama/blob/main/docs/faq.mdx) describes a five-minute default and additional memory cost for parallel requests. Managed chat requests 90 seconds by default and embeddings request 60 seconds. The CLI without a model plan retains three minutes. This is a tuning hypothesis. It does not cap simultaneous models, force eviction or change daemon settings. See [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md) for tags, running models and timing fields.

Within each Python process a single inference slot serializes embedding batches and chat calls. Waiting requests check cancellation every 200 ms and report busy after 30 seconds. The slot releases on errors. The per-account saved generation lock and existing stream cancellation path remain. Stop cancels the active stream. Ollama can queue temporary requests, independent accounts and embeddings. Waiting and loading share one status because Ollama cannot reliably distinguish them before output. A 503 reports busy. Avoid overlapping heavy builds and model comparisons. Titles remain deterministic with no background inference. No new scheduler, shared account database or analytics service is required.

## Phase 7E.1 investigation

The independent matched measurements showed nearly unchanged generation throughput. Most of the added first-response time tracked prompt evaluation. This points to prefill as the first place to measure. It does not identify a cache miss, a reload or memory pressure as the cause. The earlier Fast and Quality contexts matched 7C for the two built-in tags. The earlier 7E path added per-turn output instructions, two discovery calls and a three-minute residency request. Discovery is outside Ollama's prompt evaluation counter.

The comparison driver runs the real history responder with no authorized sources and fixed fictional history. It measures UTF-8 message contents joined by one newline before Ollama applies its template. Cloud dry-run results for the first question in each pair follow.

| Revision | Empty history | Two prior pairs | Changed suffix with two pairs |
|---|---:|---:|---:|
| 7C 42de9e2 | 3282 B | 3398 B | 162 B |
| 7E f6047ea | 3558 B | 3674 B | 162 B |
| 7E.1 | 2619 B | 2732 B | 31 B |

The suffix is the first prompt's size minus its common byte prefix with the next question. These are input measurements only. No tokens, cache hits, speedup or swap reduction have been inferred from bytes. The compact managed prompt retains identity, personality, untrusted-history rules, inference labels and action limits. It removes CLI instructions from clients that cannot execute them. Compact JSON places the changing question last. History trimming accounts for removed pairs incrementally. Evidence and memory remain authorized per request. No cross-request cache stores either. Document search still sends applicable passages and citations. Direct translations drop unrelated evidence.

Empty history approximates the paired temporary path. Saved chat also reads SQLite and checkpoints at most every 350 ms. Native temporary sessions have a distinct app prompt and two-pair in-memory history. The comparison bypasses persistence, network polling, UI paint and document indexing. Use the real clients to measure those separately.

The prior hardware run reported swap growth and precautionary stops. Multiple resident models, long contexts, concurrent builds and embedding batches are possible contributors. Shorter residency can increase cold starts. The per-process slot cannot coordinate other accounts or force Ollama to unload an idle model. No background title or summary inference, daemon changes, global locks or forced evictions are used.

## Copyable Codex Local verification handoff

Use a clean checkout of the reviewed PR #8 head in a full clone. Use an isolated test account with existing built-in tags and no private plugins. Do not install models or change Ollama settings. Complete builds before live tests. Check Activity Monitor → Memory, starting swap and local residency. Pause on rising swap, yellow/red pressure or competing inference. Stop a run with Control-C. Do not run a second mode until memory pressure settles. Avoid sharing raw service inventories.

~~~zsh
git rev-parse HEAD
LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
python3 -IB scripts/evaluate_models.py
ollama list
ollama ps
~~~

### Matched comparison

From the reviewed checkout export three isolated copies and use the same driver in all three. Dry mode replaces the inference transport. No production history or settings are read.

~~~zsh
bench="$(mktemp -d)"
for ref in 42de9e2 f6047ea HEAD; do
  mkdir "$bench/$ref"
  git archive "$ref" | tar -xf - -C "$bench/$ref"
  cp scripts/compare_prompts.py "$bench/$ref/scripts/"
  python3 -IB "$bench/$ref/scripts/compare_prompts.py" --rounds 1
done
~~~

Run one mode at a time. Each invocation uses four fixed turns per round with alternating questions. Observe pressure before repeating in reverse revision order. Discard the first round as warm-up and separate cold calls. Use the same model, power state, Ollama version, language, idle workload and context for all revisions. Compare model loading, prompt counts, prompt duration, first callback and total medians. Record only aggregate results. Repeat with mode=fast after the previous model expires naturally. A second pass with --defaults isolates the effect of the original context and keep-alive settings. The benchmark cannot directly observe Ollama prefix-cache hits.

~~~zsh
mode=quality
for ref in 42de9e2 f6047ea HEAD; do
  python3 -IB "$bench/$ref/scripts/compare_prompts.py" --live --mode "$mode" --rounds 3 --pause 6 > "$bench/$ref-$mode.jsonl" || break
done
~~~

### Bilingual and resource checks

The evaluator defaults to Quality only. Use one checkpoint per mode. The 31 cases include synthetic evidence, previous turns, embedded instructions, dates, weights, negation, bilingual text, exact literals, code, fractions and JSON. Run small batches. Repeat the second command until finished equals scheduled. Changing the case schedule, mapping or evaluator invalidates a checkpoint. Use a fresh file after changing installed model weights. The checkpoint stores numeric metrics, case and routing labels, model identifiers and outcomes. Keep it local.

~~~zsh
mode=quality
report="$bench/$mode.json"
python3 -IB scripts/evaluate_models.py --live --mode "$mode" --repeat 2 --pause 8 --limit 5 --checkpoint "$report"
~~~

~~~zsh
python3 -IB scripts/evaluate_models.py --live --mode "$mode" --repeat 2 --pause 8 --limit 5 --checkpoint "$report" --resume
~~~

A nonzero result flags a failed check, rejection, error or interruption. A cancelled turn is retried on resume. Provider errors stop the batch and remain in the report. Use --case to select individual cases and --review on an interactive terminal to inspect synthetic replies. The Python code check compares syntax trees for simple accepted forms without execution. Review other valid implementations manually.

Group by mode, actual tag, residency and path. Compare ordinary stream separately from translation and other buffered contracts. A rejected draft never reached the client. A delivered-failed-check result needs bilingual review. Check meaning, omitted clauses and negation independently even for passes. Check capitalization strictly for identifiers and exact outputs. Inspect Automatic with each model already loaded and both absent. A resident Quality model can legitimately handle all short prompts.

- preparation_s covers setup before the first request excluding discovery. discovery_s covers model inventory. The evaluator also requests residency for explicit modes. warm indicates reported residency, not a proven cache hit.
- load_duration, prompt_eval_duration and eval_duration are provider nanoseconds. Counts and tokens_per_second describe the final attempt. The attempts array retains provider counters for every completed attempt.
- validation_s and callback_s are accumulated local seconds when available. first_s measures first visible callback and elapsed_s includes retries. The evaluator uses a no-op callback. Durations can overlap. Medians use passing rows only.
- On two disposable clients repeat Stop, Clear, reload, Forget browser, saved reconnection, permission revocation and model changes. Verify temporary replies never persist. Check both locales and confirm switching to Quality requires a user action. Monitor swap during cancellation, document work and consecutive short requests. Keep Quality as default until independently approved.
