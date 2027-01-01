#!/bin/zsh
set -eu
cd "${0:A:h:h}"
python=$(python3 -c 'import sys; assert sys.version_info >= (3,10); print(sys.executable)')
out="${LOCAL_INTELLIGENCE_BUILD_DIR:-$PWD/.build}"
mkdir -p "$out/cache"
stage=$(mktemp -d "$out/stage.XXXXXX")
app="$stage/Lemma.app"
res="$app/Contents/Resources"
mkdir -p "$res" "$app/Contents/MacOS"
flags=(-swift-version 5 -target "$(uname -m)-apple-macosx14.0" -module-cache-path "$out/cache")
xcrun swiftc "$flags[@]" -parse-as-library macOS/*.swift -o "$app/Contents/MacOS/Lemma"
xcrun swiftc "$flags[@]" scripts/Icon.swift -o "$stage/icon"
"$stage/icon" "$res/Lemma.icns"
cp macOS/Info.plist "$app/Contents/"
cp -X LICENSE THIRD_PARTY_NOTICES.md "$res/"
cp -X identity.py local_intelligence.py conversation.py desktop.py documents.py library_search.py memory.py personality.md "$res/"
cp -X scripts/updater.py "$res/"
mkdir -p "$res/scripts"
cp -X scripts/updater.py "$res/scripts/"
cp -X history.py web_release.py remote_settings.py trusted.py remote_chat.py chat_contract.py "$res/"
if [[ -n "${LEMMA_RELEASE_KEY:-}" ]]; then cp -X "$LEMMA_RELEASE_KEY" "$res/release.pub"; fi
print -r -- "$python" > "$res/python-path"
plutil -lint "$app/Contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify --strict --verbose "$app"
if [[ -e "$out/Lemma.app" ]]; then
  mv "$out/Lemma.app" "$stage/previous.app"
fi
mv "$app" "$out/Lemma.app"
echo "Built $out/Lemma.app"
