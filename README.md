# Lemma

A friendly assistant with read-only access to local documents on macOS. Ask a question, then use the numbered passage references to check the answer. The controller supplies the references. The model can still misunderstand the evidence.

## Native Mac app

Run `zsh scripts/build-mac.zsh` from a local checkout with Xcode, Python 3.10+ and local Ollama installed. Run `zsh scripts/test-mac.zsh --live` to exercise the bundled controller with temporary memory files and a sample document. Launch `.build/Lemma.app` or install it in your user Applications folder. On synced drives use a local LOCAL_INTELLIGENCE_BUILD_DIR outside the sync folder for signing. The binary targets macOS 14+ on the build machine's architecture. It is ad hoc signed for local use. No Apple developer account or server is required.

The SwiftUI application bundles the Python controller source and personality. It starts the exact local Python interpreter recorded when built, in isolated mode, over private pipes. Rebuild after changing the Python installation or bundled source. Ollama must be running locally. Qwen 3.5 27B is the default conversation model in the app and CLI. Select the 9B profile from the toolbar or use `chat --model qwen3.5:9b` for a faster response. Noninteractive CLI ask and query keep their previous 9B default.

- Return sends. Shift-Return adds a line. Escape stops generation and resets the model's recent context. Command-N starts a fresh chat.
- Command-O selects a trusted folder and enters Documents mode. Use the composer control to switch back to Chat. Click Sources below an answer to inspect the supplied excerpts. Subfolders are off by default. Use a dedicated folder or the CLI for name exclusions.
- Command-Shift-M opens the memory editor. Switching Personal or Work clears the conversation and disconnects the folder. Lemma keeps no transcript on disk. Only the two most recent exchanges per mode are supplied with follow-up requests. Selecting or disconnecting a folder restarts the controller.
- Use the Memory editor for saved facts. The slash commands described below apply to the terminal.

## Per-account settings

Each person needs their own macOS account. Personal and Work are contexts within an account. No user switch, remote login or network service is included. The generic default is Assistant with a friendly tone. To try another name in Personal, run this once from Terminal. An existing file is left untouched.

```zsh
(
  set -e
  umask 077
  setopt noclobber
  mkdir -p "$HOME/.config/local-intelligence/settings"
  print -r -- '{"name":"River","personality":"analytical"}' > "$HOME/.config/local-intelligence/settings/personal.json"
)
```

Use settings/work.json for Work. Each file accepts only name (1–32 characters starting with a letter) and personality (friendly, concise or analytical). The limit is 1,024 UTF-8 bytes. Use a display name, never sensitive information. Both chat and document prompts receive the selected assistant identity. Restart CLI chat or start a new native conversation after changes. The app remains branded Lemma. Its reply label updates when the controller sends text or a completed reply.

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

All matching saved items are included with each relevant local chat request. Only items marked for research reach interactive document answers. They are never used for embeddings. Standalone query, ask, search, list and read ignore personal memory. Use `chat --no-memory --no-profile` to omit saved facts and profile text. Assistant settings still apply.

Memory is plain UTF-8 JSON in `~/.config/local-intelligence/memory-personal.json` or `memory-work.json`, created on first save with owner-only file permissions. Keep secrets out. Each scope allows up to 50 entries or 4,096 UTF-8 bytes of text total, with 512 bytes per entry. Malformed or overly permissive stores are rejected. If needed use `--no-memory` while investigating.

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
