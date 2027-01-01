# Saved chats on this Mac

The main chat stays temporary. On Mac choose Personal or Work, then **Saved chats** and New. On the paired phone use the history drawer after the Mac owner enables reading. Pick a source at creation or leave it off. Switch back to Temporary for a separate conversation. There is no automatic conversion or merge. Temporary phone questions stand alone. The worker holds one temporary job in memory. Stop cancels the request and removes the partial reply. Clear removes the tab's messages, draft and latest job. Saved chat Stop still preserves its checkpoint for review and reconnect.

The browser prepares a signed cleanup request for page navigation. Reload also retries cleanup using an opaque job ID in tab session storage. The ID contains no message content and cannot authorize retrieval. Cleanup may fail when offline or when the OS closes the browser. Without signed polling, active jobs expire after 60 seconds. Finished jobs expire at most 60 seconds after completion. The worker checks the pairing and permissions independently every half second. Forget browser revokes the pairing and discards its job. Revocation cannot recall text previously copied or already displayed elsewhere. Disposal releases application references without guaranteeing physical RAM erasure.

Search current and archived views separately. Open a hit to read around the match and return to the latest messages to continue. Pinned chats precede recent ones. A first question supplies up to 44 title characters with basic URL, email and long-number masking. This is no guarantee of anonymity. Rename as needed. Export creates an independent plain-text copy including prior attempts. Deleting one or all chats requires confirmation. Check scope before confirming.

## Who can see what

The original desktop controller and foreground phone preview have no shared transcript. The SwiftUI saved workspace invokes the bundled history.py over private pipes. The login worker opens the same account-local store and exposes signed /history and /live requests using existing pairing, nonce, origin and body checks. There is no separate listener, external sync or browser history database. A trusted local account and disk protection remain essential.

* Each pairing starts with no history grants. Personal → remote controls → Saved chats enables read, create/continue/stop, organization, deletion and export. Read is required for all other grants. Update administration is separate. The server fixes remote scope to Personal. Work databases are local only.
* Read covers all eligible Personal threads. Anyone with read can copy displayed text. Export controls the built-in bulk transcript action. The server rechecks grants and pairing revisions during operations. Revocation prevents subsequent authorized fetches. It cannot recall screenshots, downloads, copied text, offline pages or bytes already delivered.
* A thread uses zero or one private source category. Every turn, follow-up, manual title and search hit inherits that dependency. The Mac checks the selected profile, entire memory store or approved library passage fingerprint. Changing even an unrelated item in that set can invalidate a thread. A missing grant, changed stamp or unavailable source prevents remote retrieval and reuse. Bulk remote deletion refuses to act across inaccessible threads. Restoring identical data and grants may restore visibility.
* On the Mac, historical messages remain readable when their source disappears. Start a fresh chat for current evidence. Citations describe passages supplied then and confer no filesystem access. Each new document question uses the approved snapshot. Replace imported files explicitly. Never paste secrets into a source-free thread expecting automatic detection.
* Saved answers can include private quotations. No source database, raw model response, separate reasoning field or system prompt is intentionally archived. Review what the model actually prints. Explicit memory management is independent. Removing a memory leaves saved discussions intact. Search for related terms and delete those chats separately.

## Storage and delivery

Each account has separate personal.sqlite and work.sqlite files under `~/Library/Application Support/Lemma/Remote/Conversations`. Owner-only directories and files, a shared schema lock, SQLite transactions, foreign keys and rollback journals protect short updates. Inference runs outside transactions. See [migration and recovery](HISTORY-RECOVERY.md).

* chats holds random IDs, timestamps, manual title flag, revision, pin, archive, source and fingerprint. turns uses a stable submission ID plus role to identify each question and response, an increasing sequence, model, timestamps, status, references and superseded flag. requests binds create/send tokens to request digests. Single deletion cascades through turns and invalidates digests while retaining opaque replay tombstones.
* Clients poll revisions and fetch pages of 32, including the last sequence to refresh partial answers. Stale edits must refresh. A saved generation owns an account-wide advisory lock across both scopes. Busy callers can retry later. This does not schedule other accounts or temporary inference.
* Replies checkpoint roughly every 350 ms while text arrives. Stop preserves the last saved partial text. A producer lost on restart is marked interrupted on subsequent transcript read once the lock is free. Completed, stopped, failed and interrupted states survive disconnects. Retry appends a new attempt and supersedes the last for prompting. Reconnect reads current state without requesting fresh inference.
* Only completed, non-superseded pairs in this thread enter the structured history field. Change HISTORY_BUDGET and SOURCE_BUDGET in history.py to tune the last 16 pairs within 6,000 serialized UTF-8 bytes for 27B, 10,000 for 9B or 3,000 with sources. These are approximations. Older details can fall out of context. No summaries, embeddings, autonomous memory writes or background title model.
* Search uses NFKC and case folding with literal substring matching, including Chinese text without spaces. Avoiding an FTS token index also avoids stale search copies. Searches scan eligible text. On a Linux fixture with 3,980 turns including one 2,000-turn chat, median Chinese search took about 11 ms and first list and transcript pages under 1 ms each. Source checks, model, browser and network time are additional.
* Phone rendering builds text nodes and a Markdown subset. Native rendering supports inline formatting and code with more limited tables and links. Generated markup is untrusted.

## Local Codex handoff

Run from this branch with fictional fixtures. The check script isolates HOME and disables live inference. macOS includes Swift build, browser verification and WebKit smoke checks.

```sh
LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
HOME="$(mktemp -d)" python3 -B scripts/measure_history.py
```

For an environment with Playwright and Chromium already available, use the installed executable path. These browser tests intercept traffic and use simulated model output.

```sh
HOME="$(mktemp -d)" python3 -B scripts/check_history.py /usr/bin/chromium
HOME="$(mktemp -d)" python3 -B scripts/check_software.py chromium /usr/bin/chromium
```

Before release, use isolated test accounts and a separately authorized private test pairing. Leave live services, signing credentials and private plugins untouched.

1. Verify the [release sequence](RELEASES.md), native bundle, Dock art, scope changes and paired temporary mode. Confirm no history files appear from temporary use alone.
2. Create a saved Personal trip plan. Grant read only, verify read-only Safari, then enable write. Ask “Make day two shorter” on iPhone. Check the answer on Mac without reopening. Repeat with “把第二天的安排翻译成英文” and both local model sizes. Inspect context fit and memory pressure.
3. In both locales check keyboard, safe areas, Home Screen, light/dark mode, scrolling while streaming, Stop, regenerate, copy code, suspend Safari and reconnect. Confirm exactly one accepted turn after a dropped acknowledgment. Exercise simultaneous edits and deletion.
4. Add a fictional approved document. Ask for a citation and a follow-up. Revoke during generation and verify no title, search hit, export or subsequent prompt access. Remove the snapshot. Check Work and a second account remain isolated. Verify re-pairing starts without grants.
5. Search Chinese substrings, rename, pin, archive, export and confirm deletion. Rehearse backup, restore and code rollback on disposable copies. Record results without content. Block release for data loss, unauthorized access, false completion or unsupported migrations.
