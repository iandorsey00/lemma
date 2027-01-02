# Lemma development roadmap

## Purpose

Lemma is a private, local-first personal AI assistant. The purpose is to help people think, create, manage their digital environment and pursue lifelong learning while protecting their privacy and autonomy.

## Available today

Lemma can chat, search a selected folder, critique plans and cite passages. The controller keeps personal and work memories separate. Only explicit commands save, review, correct or forget memories. The native macOS preview uses SwiftUI, streams 27B by default and offers a 9B option. Ordinary conversation is temporary. The model cannot modify documents or execute shell commands.

## Deployment

Lemma provides per-account settings and a local chat request contract. Before remote use, bind authenticated devices to separate account workers, verify denial across accounts and test revocation. Then test private connectivity. Keep Ollama on loopback.

## Phase 7D.1 · Remote release management

Prioritize the 0.7.3 maintenance bootstrap before 0.8.0 candidate rollout and Phase 7C conversation continuity. Validate the historical stable updater, signed channel transitions, browser-specific permissions and independent recovery on a test Mac. See [release operations](RELEASES.md). Native installation and independent signing-device provisioning remain separate milestones.

## Proposed next steps

1. Evaluate memory and retrieval on everyday tasks. Check for stale preferences, missed evidence and unwanted searches. Decide whether selective retrieval is useful before increasing memory capacity.
2. Evaluate the native preview with long replies, keyboard navigation, separate personal and work memories, and document excerpts. Identify any context or accessibility issues before expanding access.
3. Introduce document changes only after previews, per-action confirmation and recovery are dependable. Evaluate application control separately.
4. Explore device access from an iPhone with authentication and an explicit device list.

## Open decisions

Does the interface or search quality cause more friction? Test representative questions against known documents. Consider OCR if scanned pages repeatedly block useful work.
