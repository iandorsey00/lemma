# Paired mobile review · 0.11.0-rc.1 draft

Review after [8A.1](MEMORY.md). The Mac remains authoritative. The pairing screen, launch name and icon are generic. An authenticated response supplies the instance name, optional private logo and wallpaper. Use the sliders button for appearance, model defaults, memory review, temporary clearing, connection and authorized software controls. Settings never sign releases. No remote Work access, bulk memory deletion, memory export or activation.

| Fictional Chromium fixtures | Previous 54480df | Current | Memory review |
|---|---|---|---|
| English | [Before](docs/mobile/en-before-chat.png) | [After](docs/mobile/en-after-chat.png) | [Dark](docs/mobile/en-after-review.png) |
| 简体中文 | [之前](docs/mobile/zh-Hans-before-chat.png) | [之后](docs/mobile/zh-Hans-after-chat.png) | [深色](docs/mobile/zh-Hans-after-review.png) |

## Integrated browser checks

| Synthetic Chromium | Phone chat | Phone memory | Desktop chat | Desktop memory |
|---|---|---|---|---|
| English | [Light](docs/release/en-after-chat.png) | [Dark](docs/release/en-after-review.png) | [Light](docs/release/en-desktop-chat.png) | [Dark](docs/release/en-desktop-review.png) |
| 简体中文 | [浅色](docs/release/zh-Hans-after-chat.png) | [深色](docs/release/zh-Hans-after-review.png) | [浅色](docs/release/zh-Hans-desktop-chat.png) | [深色](docs/release/zh-Hans-desktop-review.png) |

On a laptop use the private browser origin and [enroll separately](MULTI-DEVICE.md). The drawer shows full titles. The chat bar limits long titles to two lines. Command or Control with K searches permitted history, comma opens settings and Return sends. Option + / focuses the composer. Escape stops active generation outside dialogs. Some browser or OS shortcuts take precedence. All actions remain available through controls. Verify keyboard behavior on actual Safari. The earlier comparison above is from Phase 8B.

## On iPhone

1. Connect to the existing private Tailscale service in regular Safari. Keep the original browser available for comparison.
2. To try standalone mode in a disposable account, use Share → Add to Home Screen. Enable Open as Web App if offered, then Add and launch from the icon. Test both surfaces before traveling.
3. Expect independent storage. A nonexportable signing key lives in IndexedDB. If the app requests a code, it has no usable pairing. You need a fresh code from the Mac. Use [separate enrollment and grants](MULTI-DEVICE.md) for each browser that requests a code.
4. Verify the instance identity and connection. The default chat is temporary. Each question stands alone. Choose a source for one question or use New saved chat in navigation for continuity with a fixed source. Use the title bar to leave a saved chat. Select a model at the composer. Return inserts a newline and Command/Control-Return sends outside composition. Escape dismisses input and stops active generation. Native dictation depends on keyboard and OS settings.
5. Review exact wording and provenance in Memory. Counts exclude restricted and inactive records. For conflicts, explicitly keep both or cancel, edit the existing record and dismiss the suggestion. Tentative text stays restricted across edits. Confirm as fact changes who can retrieve it. Forget leaves conversations intact. Source references can outlive an item's availability.

### Compatibility evidence

[Apple’s iPhone guide](https://support.apple.com/guide/iphone/turn-a-website-into-an-app-iph42ab2f3a7/ios) and [WebKit’s Safari 17.2 note](https://webkit.org/blog/14787/webkit-features-in-safari-17-2/) are device review references. The cloud network blocked direct access to those pages. Reviewed WebKit's official [manifest parser](https://github.com/WebKit/WebKit/blob/main/Source/WebCore/Modules/applicationmanifest/ApplicationManifestParser.cpp), [theme color handling](https://github.com/WebKit/WebKit/blob/main/Source/WebCore/html/HTMLMetaElement.cpp) and [website data store API](https://github.com/WebKit/WebKit/blob/main/Source/WebKit/UIProcess/API/Cocoa/WKWebsiteDataStore.h). WebKit recognizes standalone display and distinct data stores including IndexedDB. These APIs do not guarantee Safari transfers a particular key to an installed app. Verify on the intended OS before relying on it. There is no service worker, private media URL, offline inference or cross-browser key transfer.

### Boundaries and recovery

Only appearance choices and model defaults persist as preferences. Application code keeps drafts in the page. Closing or reloading can lose them. Browser or OS behavior such as screenshots, dictation, clipboard history or app-switcher previews is outside this guarantee. Stopping or clearing temporary output discards the job. Page departure attempts cleanup and a bounded server timeout remains in force. The client shows up to 20 temporary pairs. Saved sends use Mac revisions and request IDs. Reconnect reads current state without automatically reposting a prompt. Check the latest messages before retrying after an uncertain send.

The worker authenticates every operation. Visible saved chats refresh incrementally in 32-turn pages. Earlier pages load on demand. Memory shows 20 results at a time, revalidates every five seconds while open and closes on background or offline events. Unchanged lists use a digest of the authorized result. A lightweight signed permission check avoids downloading artwork every 30 seconds and also runs on return to the foreground. Offline and suspended pages cannot receive instantaneous UI updates. Permission changes can reset the current view. Already delivered material cannot be recalled. Never rely on hiding a button for enforcement.

## Codex Local handoff

Run from a disposable checkout. Use installed tools only. Browser scripts intercept a fictional origin. The screenshots option requires the original application commit in local Git. Keep private data out of reports.

```zsh
git fetch origin feature/mobile-experience
trial=$(mktemp -d)
git worktree add --detach "$trial/app" origin/feature/mobile-experience
cd "$trial/app"
git rev-parse HEAD
LEMMA_LOOPBACK_TEST=1 sh scripts/check.sh
HOME="$trial" python3 -Bm unittest -v test_memory_privacy test_memory_capacity
```

With a preinstalled Playwright environment and browsers, set the two local environment variables to the existing browser directory and Chromium executable. Omit the browser commands if unavailable. The macOS check above also runs a native WKWebView smoke test.

```zsh
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
HOME="$trial" python3 -Bu scripts/check_mobile.py --engine webkit
HOME="$trial" python3 -Bu scripts/check_mobile.py --executable "$CHROMIUM" --screens "$trial/screens"
HOME="$trial" python3 -Bu scripts/check_history.py "$CHROMIUM"
HOME="$trial" python3 -Bu scripts/check_software.py chromium "$CHROMIUM"
```

In a separate disposable account test Safari and Home Screen independently. Pair both independently. Revoke one and confirm only the other still works. Run both languages. Check VoiceOver order, text enlargement, landscape with keyboard up, Chinese candidate selection and dictation, safe areas, private wallpaper contrast, copy actions, scroll while generating and resumption after lock and network change. Revoke access during review. Verify both Studio cases, stale edits, lost acknowledgments, saved chat continuity and temporary cleanup. Check unprivileged and privileged update visibility without installing anything. Stop on unexpected access or persistence.

### Synthetic observations

Single Chromium runs in cloud with routed responses, no model, private network or physical device. Values include browser automation overhead. Initial load is navigation duration. Interactive is time to a visible pairing form. List and memory timings start after the click. Heap is the browser's approximate JavaScript heap sample, not process peak. Request counts include pairing, checks and recovery. Timing varies with host scheduling.

| Locale | Load ms | Interactive ms | List ms | Render 32 turns ms | 50 stream updates ms | Memory ms | Requests | Heap MB | Reconnect ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| English | 179 | 315 | 159 | 56 | 29 | 98 | 19 | 4.35 | 51 |
| 简体中文 | 227 | 516 | 126 | 65 | 31 | 142 | 21 | 4.35 | 232 |

The layout fixture exercises 320, 390, 430 and 844 CSS pixel widths, dark and light modes, enlarged type, reduced motion, long bilingual titles and memory, wide code and tables, synthetic composition, connection loss and scroll stability. It uses simulated account data. The separate history test uses actual pairing, signed routes, revocation, SQLite and a simulated generator. Neither substitutes for travel readiness testing.
