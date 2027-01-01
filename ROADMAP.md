# Lemma development roadmap

Lemma runs inference and stores personal data on the user's Mac. Each macOS account owns its worker, pairing registry, settings, history, memories, documents and indexes. Instances can share loopback Ollama. Keep instance settings declarative and backward compatible. Keep private data and artwork outside the application and release packages.

## 8B.1 · Release freeze

Consolidate [0.11.0-rc.1](RELEASE-PLAN.md), validate the two-device experience, independently rehearse both upgrade paths and restore both scopes. Require first-account everyday acceptance before proposing stable 0.11.0. Defer major features. Later priorities include a native macOS remote client, optional local semantic memory retrieval, stronger cross-language reliability, accessibility review and a documented compatibility and recovery bar for 1.0.

## Application baseline

SwiftUI chat supports streaming, separate Personal and Work memories, local document retrieval, localized instance settings and optional artwork. The per-user login service pairs independent browsers and verifies signed requests over private Tailscale Serve. Web worker updates and native app updates have separate installation paths. A paired browser starts with stateless Personal chat.

## Phase 7A and 7B · Remote context (historical increment)

The 0.8 draft introduced read-only access. Preserve the dynamic Dock icon introduced in 0.7.2. The Personal sidebar controls individual grants for each paired browser and manages approved file and folder snapshots. Verify direct upgrades using the deployed 0.7.1 packager and test future worker manifests before release. A question can use the Personal profile, relevant saved memories, labeled inferences, private notes or approved text documents. Temporary chat stays the default. Authorization, source selection and bounded retrieval run on the account worker. See [remote setup](README.md#read-only-personal-sources).

- **7A** Evaluate relevance and provenance with multilingual fixtures. Add mobile review and separately authorized creation, editing and deletion, each with explicit confirmation. Preserve categories, topic restrictions and the distinction between confirmed and inferred information.
- **7B** Expand approved libraries, semantic and keyword search, cited answers and summaries, coverage indicators, metadata and mobile browsing. Separate search, read, upload and download grants before expanding access. Keep each off by default. Validate types, sizes, links and boundaries. Keep modification, deletion and arbitrary paths unavailable. Treat retrieved text as untrusted.

## Phase 7D.1 · Remote release management

Prioritize the 0.7.3 maintenance bootstrap before 0.8.0 candidate rollout and Phase 7C conversation continuity. Validate the historical stable updater, signed channel transitions, browser-specific permissions and independent recovery on a test Mac. See [release operations](RELEASES.md). Native installation and independent signing-device provisioning remain separate milestones.

## Phase 7C · Conversation continuity (0.9.0-rc.1 draft)

[Saved chats](CONVERSATIONS.md) adds opt-in local SQLite history, native and paired continuation, bilingual search, streaming and separate history grants. Keep the 0.7.3 and 0.8.0 rollout ahead of this branch. Before approval, verify physical Mac and Safari continuity, real model budgets, revocation, recovery and signer policy. Future work includes scoped retention policies and indexed search if measured workloads warrant it. Memory extraction remains separate.

## Phase 7E · Model selection and language reliability (0.9.1-rc.1 draft)

Stacked on conversation continuity. Keep Quality as default pending [independent local evaluation](MODELS.md). Verify Fast and Automatic, protected translation, mixed-version history, cancellation, latency and memory pressure with both accounts before promotion. Phase 7E.1 adds bounded inference, stricter output checks and matched prompt benchmarks. Require measured warm latency, swap and bilingual results before accepting the tuning. Keep signer review independent. Advanced memory intelligence follows this work.

## Phase 7D · Unattended reliability (critical before travel)

Test service and app recovery, network outages, low disk space, Ollama and model readiness, simultaneous accounts, Fast User Switching, sleep, power loss and restart. Provide a health dashboard, redacted logs, independent device revocation and tested backup and recovery. Document login, LaunchAgent and FileVault limits. Preserve OS security.

For web assets, backend and native updates, show versions and release notes, confirm installation, verify pinned signatures and integrity, back up before migrations, install atomically where possible, check health and roll back failures. Keep update sources and commands under server control.

## Phase 8 · Personalization and interaction

- **8A (0.10.0-rc.1 draft)** [Scoped memory review](MEMORY.md) adds explicit retention, lifecycle controls, deterministic bilingual retrieval and independent paired grants. Verify native and iPhone consent, encrypted restoration and downgrade before rollout. Broader multilingual matching, inference dependency graphs and richer conflict classification remain future work.
- **8B (0.11.0-rc.1 draft)** [Paired mobile experience](MOBILE.md) adds appearance settings, a responsive composer, Home Screen launch support and independent browser enrollment. Verify actual Safari storage, accessibility and keyboard behavior before release. Attachments and personalized launch icons remain deferred.
- **8C · Document Intelligence (deferred)** Revisit after everyday testing. Review evidence quality, coverage, permissions and provenance before expanding retrieval.

## Phases 9 and 10

- **9A (medium)** Introduce narrow, read-only grants for Calendar, Reminders, Notes, tasks, approved folders and knowledge bases.
- **9B (medium)** Preview and explicitly approve consequential actions such as document organization, reports, reminders, calendar changes and predefined workflows. Support audit, cancellation and recovery. Keep retrieved content separate from executable actions and exclude unrestricted shell access.
- **10 (later)** After the API stabilizes, reuse it in a native SwiftUI iPhone client with Face ID, Keychain, voice, sharing, uploads, widgets, shortcuts, instance appearance and optional notifications.

## Verification before rollout

1. Run fictional CI fixtures for isolation, permissions, retrieval, classifications, temporary sessions, deletion, localization, concurrency, migrations and signed update recovery.
2. Verify Swift, native controls and browser signatures on macOS.
3. Exercise both accounts with real devices, private Tailscale connectivity and local inference. Check revocation during generation.
4. Rehearse restoration and rollback before unattended use.
