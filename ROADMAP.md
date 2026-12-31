# Lemma development roadmap

Lemma runs inference and stores personal data on the user's Mac. Each macOS account owns its worker, pairing registry, settings, history, memories, documents and indexes. Instances can share loopback Ollama. Keep instance settings declarative and backward compatible. Keep private data and artwork outside the application and release packages.

## Current baseline

SwiftUI chat supports streaming, separate Personal and Work memories, local document retrieval, localized instance settings and optional artwork. The per-user login service pairs one browser and verifies signed requests over private Tailscale Serve. Web worker updates and native app updates have separate installation paths. A paired browser starts with stateless Personal chat.

## Phase 7A and 7B · Remote context (immediate)

Target 0.8.0 for the first read-only increment, pending approval. Preserve the dynamic Dock icon introduced in 0.7.2. The Personal sidebar controls individual grants for one paired browser and manages approved file and folder snapshots. Verify direct upgrades using the deployed 0.7.1 packager and test future worker manifests before release. A question can use the Personal profile, relevant saved memories, labeled inferences, private notes or approved text documents. Temporary chat stays the default. Authorization, source selection and bounded retrieval run on the account worker. See [remote setup](README.md#read-only-personal-sources).

- **7A** Evaluate relevance and provenance with multilingual fixtures. Add mobile review and separately authorized creation, editing and deletion, each with explicit confirmation. Preserve categories, topic restrictions and the distinction between confirmed and inferred information.
- **7B** Expand approved libraries, semantic and keyword search, cited answers and summaries, coverage indicators, metadata and mobile browsing. Separate search, read, upload and download grants before expanding access. Keep each off by default. Validate types, sizes, links and boundaries. Keep modification, deletion and arbitrary paths unavailable. Treat retrieved text as untrusted.

## Phase 7D.1 · Remote release management

Prioritize the 0.7.3 maintenance bootstrap before 0.8.0 candidate rollout and Phase 7C conversation continuity. Validate the historical stable updater, signed channel transitions, browser-specific permissions and independent recovery on a test Mac. See [release operations](RELEASES.md). Native installation and independent signing-device provisioning remain separate milestones.

## Phase 7D.2 · Independent release authorization

The [signer prototype](AUTHORIZATION.md) adds unsigned proposals, an independent bilingual passkey review, pinned Git tag signing, publication verification and local audit records. Rehearse with a disposable GitHub App and iPhone before provisioning the isolated signing VM. Check recovery from lost phone, signing suspension and interrupted publication. Maintain separate controls for release authorization and per-account installation. Phase 7D.1 can ship on its own.

## Phase 7D.3 · Deployment and rehearsal

The [deployment kit](DEPLOYMENT.md) connects historical signed upgrades, scoped readiness, offline restoration and a separate guest practice mode. Keep production on hold for physical Mac, iPhone, GitHub App, credential custody and outage drills. Review [travel gates](TRAVEL-READINESS.md) before any extended absence.

## Phase 7C · Conversation continuity (high)

Store history on the Mac with explicit temporary sessions. Support desktop and mobile continuation, titles, rename, search, pins, export, single deletion and confirmed bulk deletion. Preserve independent memories. Add streaming, stop, retry, Markdown and code rendering. Handle concurrent edits, duplicate submissions and interrupted connections.

## Phase 7D · Unattended reliability (critical before travel)

Test service and app recovery, network outages, low disk space, Ollama and model readiness, simultaneous accounts, Fast User Switching, sleep, power loss and restart. Provide a health dashboard, redacted logs, independent device revocation and tested backup and recovery. Document login, LaunchAgent and FileVault limits. Preserve OS security.

For web assets, backend and native updates, show versions and release notes, confirm installation, verify pinned signatures and integrity, back up before migrations, install atomically where possible, check health and roll back failures. Keep update sources and commands under server control.

## Phase 8 · Personalization and interaction

- **8A (high)** Organize identity, preferences, knowledge and episodic memory. Add suggestions with confirmation, confidence and provenance, duplicate and contradiction detection, stale-entry review, search, correction, deletion, import, export, retention and explanations of context used.
- **8B (high)** Refine iPhone and iPad layouts, themes, accessibility, keyboard handling, Home Screen support and instance icons. Add sidebar search, attachments, copy, regenerate, connection and generation states, full English and Simplified Chinese parity and a subtle project link.
- **8C (medium)** Add English and Mandarin dictation, push-to-talk, voice selection, spoken replies and optional continuous conversation. Prefer local processing and require consent for external audio.

## Phases 9 and 10

- **9A (medium)** Introduce narrow, read-only grants for Calendar, Reminders, Notes, tasks, approved folders and knowledge bases.
- **9B (medium)** Preview and explicitly approve consequential actions such as document organization, reports, reminders, calendar changes and predefined workflows. Support audit, cancellation and recovery. Keep retrieved content separate from executable actions and exclude unrestricted shell access.
- **10 (later)** After the API stabilizes, reuse it in a native SwiftUI iPhone client with Face ID, Keychain, voice, sharing, uploads, widgets, shortcuts, instance appearance and optional notifications.

## Verification before rollout

1. Run fictional CI fixtures for isolation, permissions, retrieval, classifications, temporary sessions, deletion, localization, concurrency, migrations and signed update recovery.
2. Verify Swift, native controls and browser signatures on macOS.
3. Exercise both accounts with real devices, private Tailscale connectivity and local inference. Check revocation during generation.
4. Rehearse restoration and rollback before unattended use.
