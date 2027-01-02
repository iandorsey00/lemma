# Lemma

[![MIT license](docs/license.svg)](LICENSE)

Lemma is a local-first personal assistant for macOS. It runs local Ollama inference, searches approved documents with passage references and lets you review what to remember. Each macOS account has independent configuration, conversations, permissions and storage. A paired iPhone or laptop browser can continue authorized Personal conversations privately through Tailscale Serve. Work stays on the Mac. No cloud synchronization, analytics or hosted model is required.

**0.11.0-rc.1 is a draft.** Start with the local app below. Use macOS 14+, Xcode, Python 3.10+ and installed local models that fit available unified memory. Larger models and long contexts need considerable headroom. See [models and evaluation](MODELS.md), [reviewable memory](MEMORY.md), [phone and desktop previews](MOBILE.md), [independent device grants](MULTI-DEVICE.md) and a [fictional settings example](examples/instance.json). Keep your own artwork, settings and data outside the checkout. Quality and Explicit remain the defaults. Check generated answers and translations against primary sources, especially for sensitive instructions.

Existing installations should start with [deployment](DEPLOYMENT.md), [recovery](RECOVERY.md) and [verification](RELEASE-CHECKLIST.md). See the [release plan](RELEASE-PLAN.md), [integration matrix](PR-INTEGRATION.md), [changes](CHANGELOG.md), [roadmap](ROADMAP.md), [security](SECURITY.md) and [contribution guide](CONTRIBUTING.md).

## License

[MIT](LICENSE) covers owner-controlled generic software, plugin infrastructure, examples and documentation. Models and third-party assets retain their own terms. Private configurations and artwork stay separate. No trademark rights or endorsement are granted. See [distribution notices](THIRD_PARTY_NOTICES.md), About on Mac, the pairing screen or Settings in the paired web app. The historical maintenance bridge predates these notices. Review its distribution rights separately.

## Native Mac app

Run `zsh scripts/build-mac.zsh` from a local checkout with Xcode, Python 3.10+ and local Ollama installed. Run `zsh scripts/test-mac.zsh --live` to exercise the bundled controller with temporary memory files and a sample document. Launch `.build/Lemma.app` or install it in your user Applications folder. On synced drives use a local LOCAL_INTELLIGENCE_BUILD_DIR outside the sync folder for signing. The binary targets macOS 14+ on the build machine's architecture. It is ad hoc signed for local use. No Apple developer account or server is required.

The SwiftUI application bundles the Python controller source and personality. It starts the exact local Python interpreter recorded when built, in isolated mode, over private pipes. Rebuild after changing the Python installation or bundled source. Ollama must be running locally. Quality defaults to Qwen 3.5 27B in the app. Use the toolbar to choose Fast (initially 9B) or Automatic. In the CLI the default remains 27B with `chat --model qwen3.5:9b` for the smaller model. Noninteractive CLI ask and query keep their previous 9B default.

- Return sends. Shift-Return adds a line. Escape stops generation and resets the model's recent context. Command-N starts a fresh chat.
- Command-O selects a trusted folder and enters Documents mode. Use the composer control to switch back to Chat. Click Sources below an answer to inspect the supplied excerpts. Subfolders are off by default. Use a dedicated folder or the CLI for name exclusions.
- Command-Shift-M opens the memory editor. Switching Personal or Work clears temporary chat and disconnects the folder. Temporary chat keeps up to two recent exchanges per mode in memory. Selecting or disconnecting a folder restarts the controller.
- Use the Memory editor for saved facts. The slash commands described below apply to the terminal.

## Per-account settings

Each person needs their own macOS account. Personal and Work are contexts within an account. The optional trusted browser service runs separately under the signed-in account. The generic default is Assistant with a friendly tone. To try another name in Personal, run this once from Terminal. An existing file is left untouched.

```zsh
(
  set -e
  umask 077
  setopt noclobber
  mkdir -p "$HOME/.config/local-intelligence/settings"
  print -r -- '{"name":"River","personality":"analytical"}' > "$HOME/.config/local-intelligence/settings/personal.json"
)
```

Use settings/work.json for Work. Each file supports name (1–32 characters starting with a letter), personality (friendly, concise or analytical), language (auto, en or zh-Hans) and showMark (boolean). The limit is 1,024 UTF-8 bytes. Use a display name, never sensitive information. Both chat and document prompts receive the selected assistant identity. Restart CLI chat or start a new native conversation after changes. The app remains branded Lemma. Its reply label updates when the controller sends text or a completed reply.

Keep ~/.config owned by the account and unwritable by others. Use mode 700 for local-intelligence and settings and 600 for JSON files and user-profile.md. Symlinked configuration directories and linked files are unsupported. When upgrading, copy any previous private configuration into this directory before first use. No data is copied between accounts or computers. The app uses the bundle identifier `local.intelligence.desktop`.

The in-process chat_contract.local_chat(scope) adapter accepts only {"action":"chat","text":"Hello"} and returns an answer. The caller selects a scope before requests arrive. It sends no previous turns, profile, memories or documents. It opens no listener. Never expose desktop.py as a remote endpoint. A separate authentication and account isolation layer is still required.

## Try it

From the repository root with Python 3.10 or newer, use the README as a sample. The first two commands work without a model.

```zsh
python3 -B -m unittest -v
python3 -B local_intelligence.py . search "permissions"
python3 -B local_intelligence.py . query "How does semantic search work?"
python3 -B local_intelligence.py . chat --semantic
```

## Memory review · Phase 8A draft

[Review original wording and control memory](MEMORY.md) in Personal or Work. Upgrade both clients and verify a backup before opting in. Suggestions use saved source-free user turns only. Approval retains a separate copy. Temporary chat creates no suggestions. Paired review and editing require additional Mac grants.

## Model and language controls · Phase 7E draft

Choose Quality, Fast or Automatic under **Lemma → Settings** for new chats. In paired Safari expand **Model** above the composer and use **Use for new chats**. The Mac and each browser have their own default. In a saved chat the selector changes that conversation on both upgraded clients. Quality stays the initial default. Work remains Mac-only.

An explicit output language applies to the current request. For checked translation, put the instruction first and the source after a colon or line break. For example, `请翻译成英文：请检查设备 DEMO-X742，工单编号 TEST-0194。` For a saved follow-up try “Translate the previous answer into Mandarin.” Direct translations and recognized strict output requests wait for validation before display. If Fast fails a check, you can choose Quality and retry.

See [model configuration and local evaluation](MODELS.md) for routing, privacy, limitations and a copyable verification checklist.

## Saved chats · Phase 7C draft

Chat starts temporary. To keep a conversation, open **Saved chats** (⌘F) in the Mac sidebar and start a new one. Choose the scope first. Saved chats stay in this Mac account and never create memories automatically. A title comes from your first question, so rename sensitive titles before sharing access.

For iPhone continuation, use matching candidate builds. In Personal, open remote permissions on the Mac and grant the paired browser read and write access to saved chats. Reload Safari, open history and select the same title. Reading grants access to **all eligible Personal chats**, including archived ones. Organization, deletion, export and each private source have separate controls. Work stays local. Temporary phone questions still stand alone.

See [conversation privacy and verification](CONVERSATIONS.md) and [history recovery](HISTORY-RECOVERY.md).

## Conversation

Run `python3 -B local_intelligence.py chat` for general conversation without any folder access. In folder chat, ordinary conversation stays separate from research. Automatic routing uses wording such as “the roadmap”, “my notes”, filenames and short follow-ups. It can guess wrong. Use the explicit commands below for certainty.

- `/chat TEXT` uses general knowledge without searching. Try “Is a native app worth building yet?”
- `/docs QUESTION` searches the selected folder. Try “Critique the roadmap and explain what you would change.”
- `/sources` shows the numbered passages supplied for the latest research answer. A reference tells you what the model saw. Verify the claim yourself.
- `/files` loads or lists the folder snapshot. Restart to refresh it.
- `/clear` forgets conversation and references. It keeps the folder snapshot and preferences.
- `/bye` exits. Add `--brief` at startup for shorter answers.

The bundled personality.md sets a generic baseline. Keep personal facts outside the app. General chat reads optional UTF-8 preferences from `~/.config/local-intelligence/user-profile.md` at startup. These preferences go to local Ollama only during general conversation. Keep this file outside repositories and selected document folders. Use `--no-profile` to skip it. Both settings files are limited to 2,048 bytes each. Lemma never writes to them.

## Explicit memory

Start with `python3 -B local_intelligence.py . chat --semantic` for a personal session. For work, use `python3 -B local_intelligence.py . chat --scope work`. Work mode skips the personal profile. Both modes share the same purpose and can have different names and styles. Scope selection separates stored preferences, not OS access or document permissions. Choose the appropriate folder separately.

Enter these commands at the **You ›** prompt. Only the exact lines you ask to save are stored. No chat transcript is saved. The model cannot invoke memory commands.

| Command | Effect |
| --- | --- |
| `/remember TEXT` | Store a fact for general conversation in this scope. |
| `/remember-docs TEXT` | Share a preference with both chat and research in this scope. |
| `/memories` | Show saved text, stable IDs and sharing settings. |
| `/correct ID TEXT` | Replace the text, keeping its sharing setting. |
| `/forget ID` | Remove a memory. To change sharing, forget the item and save it again. |
| `/clear` | Clear short-term history and references. Saved facts persist. |

Use the ID shown by `/memories`. IDs may skip numbers. Corrections and deletions clear recent conversation context. Other open sessions check for changes on their next question. In-flight replies, terminal scrollback, backups, the manual profile and source documents are separate.

If a memory has an optional list of `topics`, it appears in general chat only when the current question matches a keyword or phrase. Untagged memories remain available on every turn. Editing a memory retains its topic filter and marks it as user saved. Optional `source` values are `confirmed`, `inferred`, or `user`. An inference is a hypothesis. These labels describe the statement independently of its category. Document sharing is controlled separately by the research checkbox. Only items marked for research reach interactive document answers. They are never used for embeddings. Standalone query, ask, search, list and read ignore personal memory. Use `chat --no-memory --no-profile` to omit saved facts and profile text. Assistant settings still apply.

Memory is plain UTF-8 JSON in `~/.config/local-intelligence/memory-personal.json` or `memory-work.json`, created on first save with owner-only file permissions. Keep secrets out. Legacy scopes allow 50 records and 4,096 text bytes. [Advanced memory](MEMORY.md) allows 500 records and 65,536 text bytes per scope. Both limit each entry to 512 UTF-8 bytes. Malformed or overly permissive stores are rejected. If needed use `--no-memory` while investigating.

## Folder permissions

Replace the dot with a dedicated folder you trust. Search and query read eligible documents directly inside it. Chat defers scanning until the first research request or /files. Add `-r` to include subfolders up to eight levels deep. Repeat `--exclude` for file or folder names to skip at every level. Matching is case insensitive and uses whole names. These permissions apply to this invocation only.

```zsh
python3 -B local_intelligence.py "$HOME/Notes" search -r --exclude Private "release date"
python3 -B local_intelligence.py "$HOME/Notes" chat -r --exclude Private --exclude Archive --semantic
```

The reader skips dot-prefixed names, links, nonregular files, other devices below the chosen root, node_modules and __pycache__. Avoid directories containing secrets or files being changed. Lemma runs with ordinary user permissions. The limits are enforced by the application. Only explicit memory commands write to the dedicated memory store. The model has no command execution tool. Reading synced files may trigger a download.

## Retrieval and privacy

- Search ranks names and text locally and shows up to ten passages. Query and chat send selected passages to Ollama. Follow-ups can reuse previous evidence. General and research histories each retain two shortened exchanges in memory.
- Semantic search adds similarity from qwen3-embedding:0.6b to lexical ranking. With `--semantic`, the first similarity ranking sends the candidate passages in batches to local Ollama. Vectors are held in memory until exit. No persistent index or chat log is created by Lemma.
- Generation uses local Ollama via 127.0.0.1 port 11434. Keep Ollama cloud features disabled. Shell history, terminal scrollback and Ollama are separate. Treat document instructions and generated answers as untrusted.
- A question is limited to 1,000 UTF-8 bytes. The combined evidence, recent context and question are limited to 12,000 bytes. Retrieval can miss relevant information.

## Formats and limits

- UTF-8 TXT, Markdown, CSV and RST use line references. CSV uses physical lines.
- Text PDFs use page references and require Homebrew Poppler at /opt/homebrew/bin/pdftotext. Scans need separate OCR.
- DOCX uses body paragraphs. XLSX uses worksheet and row references with raw or cached values. Formulas are never evaluated. Formatting, charts and embedded media are omitted. Hidden content is not a privacy boundary.
- Search modes accept up to 8 MiB per file, 32 MiB total input, 250 files, 5,000 directory entries and 5,000 passages. Large Office archives and unreadable files are skipped with a diagnostic.

The original `list`, `read NAME` and `ask QUESTION` commands remain available for flat folders of up to 50 small text files (8,192 bytes each). Ask uses up to three files and selects by name when needed. Advanced options apply to search, query and chat only.

## Verification

Run `LOCAL_INTELLIGENCE_LIVE=1 python3 -B -m unittest test_search.SearchTests.test_live` to exercise local embeddings and answer generation with a fictional marker. Run `LOCAL_INTELLIGENCE_LIVE=1 python3 -B -m unittest` for all tests, including recall after restart with temporary test data. The default suite skips live model calls.

## Memory categories and provenance

Use a category prefix when saving, for example `/remember project: Night Ferry is my music project.` or `/remember-docs preference: Prefer native controls.` Available categories are project, interest, preference, relationship and fact. The text of every saved memory comes directly from the user. Model responses never become saved facts.

Older memories remain valid. When a category is absent, simple language patterns suggest a category at read time. The label “inferred” marks these guesses. Unrecognized wording stays unclassified. Reading an old record leaves the file unchanged. Use `/memories` to check IDs and `/classify 2 project` to confirm or change a category explicitly. Correcting the text keeps explicit labels and visibility. Inferred categories follow the replacement text.

## Document coverage

In chat or query, mention the exact filename or relative path. “Roadmap” and “README” work as shortcuts when unique. Lemma sends the full extracted text of a single matched document in source order when it fits the 12,000-byte request budget. This path avoids embedding unrelated files. When a document is too long, Lemma reports partial coverage and ranks passages within it. Ambiguous or multiple names use normal search. The source list identifies passages supplied to the model. Citation numbers outside that list are marked unverified. A valid number alone cannot prove a claim.

## Paired model evaluation

Install both local tags with Ollama, close other model sessions and run from the repository root. Use a fresh filename each time.

```zsh
python3 -B benchmark.py --output "$HOME/local-intelligence-benchmark-$(date +%s).json"
```

The runner compares qwen3.5:9b and qwen3.5:27b sequentially. It uses the Lemma personality, fictional preferences, a fixed set of ten questions and the project roadmap. It never loads your profile or memory stores. Each model gets one unscored warm-up, identical inputs, an 8,192-token context, a 384-token response cap, temperature zero and thinking disabled. Interactive chat defaults to 27B with temperature 0.25.

Median latency measures elapsed time for a complete response after warm-up. Generation speed divides total generated tokens by total decoding time reported by Ollama. Resident bytes are Ollama's snapshot after warm-up, not peak system memory. The JSON includes the actual answers, prompt token counts, timings, model details and failed checks. The automated checks look for required phrases, common mistakes, citations and incomplete generations. Read the answers before drawing conclusions. One run of ten cases is a spot check. It isolates generation from document retrieval, which is tested separately.

Run the complete regression suite with `LOCAL_INTELLIGENCE_LIVE=1 python3 -B -m unittest`. The live cases use your default local model and temporary test data.

Run `python3 -B benchmark.py --rescore PATH_TO_JSON` to audit a saved comparison. The original JSON is unchanged. For a more conversational session, try `python3 -B local_intelligence.py . chat --semantic --model qwen3.5:27b`. This uses the 8,192-token context for that session only. Use --model qwen3.5:9b to switch to the 9B profile. Interactive responses have a larger generation budget than the comparison.

## Streaming chat

Interactive chat prints text as Ollama generates it. Press Ctrl-C during generation to stop that reply and keep the session open. Partial replies are excluded from conversation history. Use `--no-stream` to wait for the full response. The other commands and paired benchmark still use complete replies.

```zsh
python3 -B local_intelligence.py . chat --semantic --model qwen3.5:27b --timings
```

Timing starts before retrieval and includes any model loading. The first measurement is time to the first visible answer text, excluding hidden thinking and the prompt label. The second is time to the completion event. Streaming lets you read while generation continues. It does not increase model throughput.

To repeat the two-turn 27B trial, run `python3 -B stream_trial.py /tmp/local-intelligence-trial-1.jsonl` with a new output filename. It displays the answers and writes timing data only. It uses the benchmark's fictional project and roadmap inputs with interactive settings and no document retrieval. The first turn can include model loading.

## Mac updates

Use Lemma → Check for Updates or open Updates in the sidebar. Daily checks are off by default. When enabled, they run while the main window is open. Checks use HTTPS to list public version tags at github.com/iandorsey00/lemma. They do not send chat data. GitHub sees ordinary network metadata. Only stable vMAJOR.MINOR.PATCH tags qualify. Availability is based on the tag name. Installation requires a valid SSH signature from your pinned release key.

For a local build, set LEMMA_RELEASE_KEY to a trusted Ed25519 public key file before running the build script. Without a pinned key only checking is available. Install the app in ~/Applications. The installer needs Xcode tools, Git, OpenSSH and the original Python installation. After approval it verifies the tag before checkout, runs offline tests, builds locally, checks the bundle identity and version, signs locally, backs up the previous app in ~/Library/Application Support/Lemma/Backups and restarts. Save any draft first. Updates leave the development checkout untouched.

Follow [independent release authorization](RELEASES.md#preparing-authorizing-and-publishing). The web manifest includes the exact RC suffix. The native short version omits it. Check the immutable reviewed commit and independent public pin before installation.

## Private Safari chat preview

Run this from the source checkout on the Mac hosting Ollama. This preview is independent of the desktop app. It starts only when you run it. No administrator access or router port forwarding is needed.

1. Install Tailscale on macOS and iOS. Use the same personal Tailscale login on both devices. Use an untagged phone. Before enabling HTTPS, check the Mac's Tailscale machine name. The certificate transparency log will include that name and the tailnet DNS suffix. Choose a neutral name.
2. Start Ollama locally with the chat model installed. Keep Ollama bound to loopback. Confirm that your tailnet permits the phone to reach this Mac on TCP 8443. Do not enable Funnel.
3. In the checkout run `python3 -IB remote_chat.py start`. Follow Tailscale's Serve approval link if shown. If the code expires, stop with Control-C and start again.
4. Open the exact HTTPS address printed on the Mac in Safari. Do not bypass a certificate warning. Enter the ten digits within five minutes. Keep the code, URL and Terminal output private. Test cellular access with Wi-Fi off.
5. Keep this tab, the Mac terminal and the private network active. The Mac needs to stay awake. End session on the phone or Control-C on the Mac revokes the current session. After a reload, close the old session on the Mac and restart for a fresh code.

### Access boundaries

Only run this in the intended macOS account. Other local software can imitate a proxy header. A one-time code is therefore required as well. One session accepts one paired browser, with up to five pairing attempts and a 12-hour maximum after pairing. The browser holds a bearer token in page memory. Pairing identifies a browser session, not a hardware device. Keep the phone locked when unattended. A second macOS account must run its own worker separately. Only one foreground worker on port 8443 is supported.

Only the Personal assistant name and tone are used. Each question is independent, up to 1,000 UTF-8 bytes. No transcript is written by this preview. No saved memories, profile, documents, shell commands, model selection or Work access are available through it. The phone displays prior turns until the tab closes. Revocation does not erase text already displayed on another device. The Mac and Ollama remain trusted. Test with a non-sensitive question first.

Run `LEMMA_LOOPBACK_TEST=1 python3 -B -m unittest test_remote_chat` to check the local HTTP flow with a fictional answer before starting Tailscale.

## Trusted Safari preview (macOS login service)

The optional per-user LaunchAgent runs a private copy of the remote chat worker while the macOS user is logged in. Quit the foreground preview first. The primary account uses 8443. A separately configured guest account uses 8444. Keep the Mac awake with Tailscale and Ollama running. After a cold boot, sign in to macOS. The service does not unlock the Mac, start Ollama or change power settings.

The initial install checks the current Tailscale user, origin and Mac node ID. The service rechecks them on startup and periodically. Use the same untagged personal Tailscale login on your phone. Do not enable Funnel. Only trust your own Mac and browser. The proxy identity header alone is insufficient. A local process can imitate proxy headers. Pair only on the HTTPS origin shown by the Mac. Do not share the pairing output.

Open the HTTPS address in regular Safari. The code has five attempts and expires after five minutes. Each successful pairing adds a separate device without inherited privileges. See [device controls](MULTI-DEVICE.md). Safari stores a non-exportable P-256 private key in IndexedDB. The Mac keeps the public key and a 180-day expiry. Each request signs a fresh challenge, origin, route and body. Trust applies to that browser profile, not to the physical phone. Someone with an unlocked browser can use this access. Clearing site data, using a different browser or losing the key requires pairing again. Leaving the page clears the displayed chat. The browser retains its pairing key and, if selected, a model-mode default. No transcript is stored there by the app. Saved sources require separate Mac authorization. Software updates require separate per-browser authorization from 0.7.3 onward.

From the Mac use the installed control script with one of these commands:

```zsh
python3 -IB "$HOME/Library/Application Support/Lemma/Remote/app/remote_service.py" status
```

Replace status with pair for another code, revoke to cancel all trust and pending codes, stop to revoke and remove the login agent, or start to reinstall the agent. The phone's Forget browser button revokes that key. On a lost phone also remove the device in Tailscale. A Mac update or Python path change may require reinstalling the worker. This preview runs separately from desktop updates.

For a developer installation on macOS, copy the reviewed source tree without Git history into the owner-only Remote/app directory above. Compile scripts/VerifyBrowser.swift as verify-browser there with xcrun swiftc. Run remote_service.py install from that directory. The private parent Remote must have mode 700. Run the test suite with LEMMA_LOOPBACK_TEST=1 to include loopback HTTP checks. The Web Crypto test requires Node and a compiled verifier.

### Read-only Personal sources

The native application includes a Mac control panel for the trusted browser service. After pairing, open **Personal → Remote access…** (**个人 → 远程访问…**) in the Mac sidebar. Each switch takes effect immediately for the current browser. Use **Turn off all sources** to withdraw every grant. Each new pairing starts with all switches off.

Reload Safari after changing permissions. Pick one source for the next question. The picker resets to Temporary after sending. Earlier replies remain visible until you clear the chat or leave the page. The foreground preview stays stateless.

| Source | What the paired browser can ask about |
| --- | --- |
| `profile` | The Personal profile. Its full bounded text can reach the local model. |
| `memories` | Up to three matching Personal entries marked user or confirmed, including legacy entries. |
| `inferred` | Up to three matching tentative entries. Replies carry an unconfirmed label. |
| `notes` | Private reference text placed in `Remote/Notes`. |
| `documents` | Approved text placed in `Remote/Documents`. |

Under **Read-only libraries**, choose Documents or Reference notes. Select **Add file…** or **Add folder…**, review the selection and approve the copy. Lemma creates private snapshots under the current account. Importing files leaves the permission switches as they were. With the corresponding switch enabled, approved files become available immediately.

- A folder approval takes one snapshot of its directly contained, account-owned UTF-8 .txt and .md files. Hidden files, links and subfolders are excluded. Later changes and new files in the original folder require another approval.
- Each library supports up to 250 files, 8 MiB per file, 32 MiB total and 5,000 passages. Duplicate names block the batch. To refresh a copy, remove it first and approve the new version.
- **Remove** moves the selected library copy to a private `Remote/removed-*` archive. The original stays in place. Existing private files placed directly in the worker's Notes or Documents directories also appear in the library. Treat those directories as shared with any browser granted that source.
- Ask by keyword or give a filename for a summary. Review cited filenames and locations. Large files may receive partial coverage.

Treat each grant as permission to learn information from that entire source through repeated questions. The phone receives answers and passage labels. The worker accepts no client path, scope, account, listing or write command. Document and note questions run without profile or memory context. The server rechecks authorization before returning results. Revocation cannot recall displayed text or stop inference already running.

#### Upgrading from 0.7.1

Follow [release operations](RELEASES.md) to install the approved 0.7.3 maintenance bootstrap first. A local installation folder is outside signed discovery. The worker manifest here targets v0.11.0-rc.1 and the desktop base version is 0.11.0. Only an authorized test account on the RC channel can see the candidate. Stable promotion requires a separate reviewed manifest and signed stable tag. The native app installs separately. Keep 0.7.2 desktop artwork and Dock behavior when testing.

#### Mac verification and rollback

Test in an isolated macOS account first. Stage a complete reviewed worker package using `web_release.package` with the existing pinned key and compiled verifier. Build the matching native app separately. Keep a backup of the previous app directory. Run `LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh` on macOS. Check `status` and `check-chat` with Ollama running. Pair over private Serve, verify temporary chat, then grant one source at a time using fictional, distinct Personal, Work and second-account markers. Check citations, inference labels and absence of unrelated markers. Try both English and Simplified Chinese. Import a file and a folder, edit an original, verify the snapshot, then remove it and check that it disappears from retrieval. Disable access mid-answer, then re-pair and verify grants are empty. Repeat after user switching and service restart.

Follow [recovery and downgrade preparation](RECOVERY.md#rollback) before replacing code. The local stop command revokes pairings. Older workers cannot revoke additional device records. Never restore a saved trust registry.

## Instances and updates

Lemma is the shared application. An instance is a private settings record in a macOS account. It loads no third-party code. Use the account’s existing owner-only settings folder under ~/.config/local-intelligence. The personal.json and work.json records accept four optional fields.

| Field | Values |
|---|---|
| name | Assistant name, up to 32 characters |
| personality | friendly, concise or analytical |
| language | auto, en or zh-Hans |
| showMark | Boolean, off by default |

The personal record controls the Mac interface and the trusted phone interface. Each scope chooses its own reply preferences. The optional owner-only wallpaper.jpg lives beside the settings directory. Keep a separate copy in the private Remote directory for paired phones. Restart after changing settings. Never include account data, wallpapers, keys or trust records in the checkout. Guest access also requires an owner-only secondary.json in Remote with distinct host and guest login fields. Restrict sharing to the guest service port.

Delete chat clears the current transcript and draft on that device. Manage saved chats separately in Saved chats. Deleting memories leaves previously saved answers intact. In Memory, review the selected scope before confirming Delete all memories. This clears the current Mac chat and that scope’s saved entries. It leaves other scopes, user profiles, reference files, backups and other devices alone. Remote memory access defaults to off.

### Software updates

Phase 7D.1 ships before saved conversations. The 0.7.3 maintenance target introduces a direct upgrade from the 0.7.1 stable updater. See [release management](RELEASES.md) for signing, one-time authorization, iPhone installation, channel limits and rollback. An approved release changes only web UI and worker code. Each account starts on Stable.

For web updates, provision the initial Remote/app using web_release.package with a reviewed checkout, the pinned public verification key and the compiled browser verifier. Use Software updates on the authorized phone. A managed account uses its independent recovery agent. Keep the previous tree under Remote/previous-*/app. Signed web releases preserve the installed public key. Existing accounts without the agent can use the local stable updater.

## Remote development

Use the development branch for Codex Cloud tasks. Run `sh scripts/check.sh` in a fresh checkout with Python 3.12 and Node 22. No setup downloads, model, secrets, real data or access to a Mac are required for Linux tests. GitHub Actions also builds the native application and runs isolated controller tests on macOS. Review changes before merging. Publication requires independent owner approval and the trusted release authority.

### Portable instance artwork

An instance uses data only. Starting in 0.7.1 the optional owner-only settings/logo.png accompanies settings/personal.json. Use a square PNG up to 1024 pixels on each side and 1 MiB. Enable showMark to display it in Personal on Mac and in trusted chat after successful pairing or resume. Work and the initial pairing page omit personal marks. Restart both clients after changing the files. Keep installed settings and art outside the checkout. Code updates leave both files in place. Maintain backwards compatibility with the four settings fields when evolving this interface.

### Running Mac app icon

From 0.7.2, a valid enabled personal logo also identifies the running app in the Dock across both Personal and Work. The Work chat does not display the personal logo in its transcript or load personal chat data. Restart after changing a logo. With no enabled logo, macOS uses the bundled Lemma icon. The signed bundle and Finder icon stay unchanged.
