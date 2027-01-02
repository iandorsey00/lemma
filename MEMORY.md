# Memory review · Phase 8A draft

## Use and consent

Start on a test Mac with both clients at 0.10. Back up first. Select Personal or Work and open Memory (⌘⇧M). **Enable advanced memory** changes only this scope. Leave it disabled for mixed versions. Quality remains the model default. Temporary conversations never contribute suggestions.

In a **new saved chat with no source**, try “Remember that I prefer concise examples.” Open Memory and review the exact words. Choose Review to edit them, keep both records or explicitly replace one. Confirm only if the new wording should survive deletion of the chat. Dismiss hides that wording. Mute hides that category until unmuted. The Mac can add a record directly. Selecting Inference for a manual addition marks it tentative. Confirm as fact requires a separate decision. Repetition never changes verification.

在 Mac 上先备份并升级两个客户端，选择个人或工作空间，打开“记忆”并启用高级记忆。在不关联资料的新建已保存对话中输入“记住我偏好简洁的解释。” 打开“记忆”审核原文。保存后即使删除对话也会独立保留。临时对话不会产生建议。推测必须单独确认。删除记忆不会删除历史消息。

| Suggestion setting | What appears when you open Memory |
|---|---|
| Off | No proposals |
| Explicit (initial) | Recognized first-person remember requests |
| Occasional | One eligible explicit or first-person statement |
| Selective | Up to eight eligible statements |

Changing mode starts a new review window. The last 100 eligible turns are considered. The UI shows suggestions when opened or refreshed. An ambiguous correction, recall or deletion request directs you to review records. No natural-language instruction bypasses confirmation. CLI commands such as /remember, /correct and /forget remain direct operator commands. They do not run from generated text. In a saved chat, even text that requests forgetting can remain in the transcript. Delete the chat separately.

**On iPhone** enable Saved memories, Review memories and, only if desired, Approve, edit and forget under Remote access on the Mac. Saved chat reading is also needed for suggestions. Inferences need their own source permission. Reload paired Safari and open Memory. Confirm each change. Review text and dates before accepting. Research-shared records require Mac editing. The phone cannot enable the format, perform bulk deletion, change policy, edit lifecycle settings, export a whole collection or enter Work. Remove grants on the Mac. A new pairing inherits none.

## Storage and retrieval

Original Lemma memory uses separate 0600 UTF-8 files under the account's private configuration directory. At 50 records and 4096 total text bytes per scope, a second SQLite database, FTS index and embedding cache would add migration and deletion work for a small bounded scan. Version 2 retains the file names, data and stable numeric keys and raises the limits to 500 records and 65,536 UTF-8 text bytes per scope. Metadata includes category, original verification source, lifecycle state, pin, appointment dates, origin, opaque chat and turn identifiers where available, and timestamps. Imported dates indicate import time. Edits retain the latest wording only. The monotonically increasing file revision protects the whole collection. There is no confidence score, model-generated fact database or revision text archive.

A short directory lock serializes writers. The reader checks ownership, links, format, bounds and fields. Writes use an owner-only temporary file, fsync and atomic replacement. Interrupted staging can leave private .memory- files. They are never read as active memory. Suggestions are computed from SQLite in a transaction using only completed, non-superseded user questions from source-free chats. Approval rereads that source under the same history lock used for deletion. Dismissals store up to 256 normalized wording hashes, which are potentially guessable. Clear scope removes them and resets the review window. No pending text, translation, assistant message, document extract or embedding is written by the suggestion engine.

Advanced retrieval applies scope, status, expiry, source and topic restrictions before matching. Exact words and identifiers, Chinese bigrams and a small bilingual vocabulary provide deterministic matching. Confirmation, pin and recency break ties. At most three results and 1024 text bytes are selected. No background inference runs. This narrowly scoped vocabulary can miss paraphrases and suggest related but distinct topics. A conflict hint is an invitation to compare records, never a replacement decision. Select Keep both for contextual differences. Replacement deletes the original text and retains its ID. Review dates flag records without changing truth. Expiry takes effect at the start of the chosen local calendar date. Expired, archived and outdated items stay reviewable locally until deleted. Remove an expiry in Edit to make an otherwise active record usable again.

Choose a memory source when creating a saved chat. The answer references the IDs actually supplied after prompt fitting. Search Memory for #ID to inspect the current wording, category, origin and state. These IDs describe inputs, not model reasoning or evidence of influence. A direct translation drops unrelated context. Displayed history can still quote previous values. Use search and Forget matching memories to review and delete a filtered set. Export approved results writes a separate plaintext file. Use encrypted storage.

## Boundaries and recovery

| Event | Result |
|---|---|
| Source chat deleted | Pending proposal disappears. Independently approved wording survives. Opaque IDs do not confer access. |
| Document removed or document, profile or memory grant revoked | No source-bound chat is eligible for extraction. Existing source fingerprints and grants protect historical reads, search, titles, export and continuation. |
| Memory edited or replaced | Current wording changes under revision control. Previous text is not kept in the record. A changed memory snapshot can invalidate the entire linked conversation. |
| Memory forgotten | Its text leaves the store. Past answers still exist locally. Remove related chats and independently retained exports when needed. |
| Inference corrected | Tentative status persists on review edits until explicit confirmation. No inference graph or derived summaries are generated. Existing independent inferences must be reviewed separately. |
| Device permission or pairing changes | Signed requests require current grants. A grant revision change invalidates pending edits. An open panel refreshes every five seconds and clears on page hide. Already delivered text cannot be recalled. |

Recognition is intentionally limited. Secret and sensitive-topic patterns are safeguards, not comprehensive detectors. Never type credentials into chat or memory. Confirm names, speaker, negation, dates, quantities, deadlines, components and temperatures against the original. Prior bilingual evaluation missed meaning changes even after automated validation. No model translation is promoted. Users can still paste inaccurate or sensitive material manually. An untrusted paired device with write access can change approved data. Grant it only when appropriate.

Before activation, use the coordinated recovery kit on encrypted media with clients idle. Verify a staged restoration. The file changes only on explicit activation, never on install, list or code rollback. **Older clients reject version 2** and cannot safely use affected memory features. To downgrade, back up again, review expired and inactive entries, resolve them individually and choose Return to legacy format on the newer Mac. Verify both scopes before rolling code back. This preserves current legacy fields and verification, drops advanced metadata, dates and suppression settings, and restores older retrieval behavior. Legacy retrieval can include all untagged records. Recover an exact older state only from a separately retained snapshot, reviewing any later deletions before use. Neither JSON replacement nor SQLite deletion erases previous backups or guarantees physical erasure.

## Independent Codex Local retest

Use a clean full clone and disposable homes. Never use production stores, real credentials or live inference for these commands. Run from the PR #9 head.

~~~zsh
git rev-parse HEAD
LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
sandbox="$(mktemp -d)"
HOME="$sandbox" python3 -IB scripts/evaluate_memory.py --limit 20 --checkpoint "$sandbox/results.json"
HOME="$sandbox" python3 -IB scripts/evaluate_memory.py --resume --checkpoint "$sandbox/results.json"
~~~

The offline corpus reports failure indices and classes. The checkpoint contains group timing, match counts and approximate context sizes. The full-capacity synthetic benchmark reports median and p95 duration over 30 trials each for reads, lookup including load, and atomic rewrites. No embedding or generation measurements are inferred from this. Integration cases use disposable stores and mocked generation.

With Playwright and Chromium already available run the signed client simulator.

~~~zsh
HOME="$sandbox" python3 -B scripts/check_history.py "/Applications/Chromium.app/Contents/MacOS/Chromium"
~~~

In a disposable signed-in Mac account and paired Safari, verify both languages, a Work-only example, a translation request, a tentative inference, a contradiction with both choices, expiry, pinning, a rejected prompt, an interrupted approval and simultaneous edits. Withdraw grants while a confirmation is open. Delete the source before and after approval. Try retrieval with and without grants. Check temporary cleanup and model choice. Exercise encrypted staging, failure recovery and format downgrade in the separate recovery draft. Report only revision, pass counts, time, memory pressure and redacted failure classes.

### Inference privacy retest

Verification travels in the legacy source field. Origin records provenance. An Inference category always restricts verification to inferred, including during import and on reading conflicting older files. The next successful write persists the conservative interpretation. Changing category, correcting text or replacing a tentative item preserves that restriction. Only **Confirm as fact** promotes it and moves an Inference category to Knowledge. Ordinary prompts and approved exports exclude tentative records. Use the separate inferred source to retrieve them.

Run both corrected clients together. Older advanced builds can ignore the category restriction on historical files. Close stale sessions, verify a backup and review affected items locally before restoring any remote grants. Previously exported copies and text already delivered to a client cannot be recalled.

### Capacity and downgrade checks

Archived, outdated and expired records occupy space. Replacement removes the old record. Suggestions do not consume a slot. Editing and replacing at capacity check the final result. The Mac displays the authoritative totals. Browser counts include visible active records only. Verify a staged backup with the coordinated recovery kit before activation. Update **both** clients first, including any older 0.10 previews. Older readers can reject larger files. Conversion to legacy requires resolving all inactive and expiring records, meeting both legacy limits and fitting the old 32 KiB file. No automatic trimming occurs.

A Linux sizing experiment changed only validation ceilings in a disposable reader. Across 30 trials each at 50/4,096 and 500/65,536, median read was 0.83 and 14.19 ms, loaded match 1.63 and 24.99 ms, locked rewrite 9.22 and 43.2 ms. The larger scan still supplies at most three records and 1,024 text bytes. Retain JSON and remeasure with the offline harness on the Studio. Run the independent boundary and privacy suites with a temporary home.

```zsh
HOME="$(mktemp -d)" python3 -Bm unittest -v test_memory_privacy test_memory_capacity
```
