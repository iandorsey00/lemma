# Lemma · Distribution notices

The MIT license covers owner-controlled generic code, plugin infrastructure, examples and documentation. It grants no trademark rights or permission to imply official endorsement through Lemma branding. Private configurations, documents, artwork, credentials, conversations and memories are outside this distribution.

The reviewed distribution uses local application source and system APIs. No vendored third-party library, downloadable font, model weight or external web asset was identified in the candidate. Preserve all upstream notices if adding redistributed components.

- Python and its standard library run from a separately installed interpreter. SQLite is supplied by that installation. SwiftUI, Foundation, AppKit, WebKit, PDF and graphics facilities, CryptoKit, system symbols and fonts where used are supplied by the platform. Apple's developer and platform terms apply. Inspect the actual signed bundle for runtime libraries before any binary distribution.
- Ollama is a separate inference service. AI models and embeddings, including Qwen variants, retain their own licenses and usage terms. Check the specific model card and redistribution terms for each version. No model files or model licenses are conveyed by Lemma's MIT grant.
- Tailscale, Git, OpenSSH and Poppler's optional pdftotext utility are external tools. Poppler has GPL obligations if redistributed. No copy of those executables is included. Review their respective licenses before bundling them.
- Xcode, Swift tools, Node.js, Playwright, test browsers and GitHub Actions are development or build dependencies. Their own licenses and service terms apply. No third-party browser runtime or JavaScript library is bundled.
- The native mark is drawn by the project's icon script. The generic touch mark and interface drawings are local project assets. The interface uses system fonts. Example screenshots use synthetic content. No private artwork is needed.

This inventory applies to the reviewed source distribution. Check any downstream packager, optional dependency or contributed asset separately.
