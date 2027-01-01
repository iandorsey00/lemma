#!/bin/zsh
set -eu
cd "${0:A:h:h}"
out="${LOCAL_INTELLIGENCE_BUILD_DIR:-$PWD/.build}"
xcrun swiftc -swift-version 5 -target "$(uname -m)-apple-macosx14.0" -module-cache-path "$out/cache" -parse-as-library macOS/Controller.swift macOS/Appearance.swift scripts/Smoke.swift -o "$out/check"
sandbox=$(mktemp -d "$out/local-intelligence-test.XXXXXX")
resources="$out/Lemma.app/Contents/Resources"
mkdir -p "$sandbox/Library/Application Support/Lemma/Remote/app"
chmod 700 "$sandbox/Library/Application Support/Lemma/Remote"
echo v0.8.0 > "$sandbox/Library/Application Support/Lemma/Remote/app/VERSION"
result=$(HOME="$sandbox" python3 -IB "$resources/remote_settings.py" <<< '{"action":"status"}')
[[ "$result" == '{"paired": false}' ]] || exit 1
HOME="$sandbox" "$out/check" "$out/Lemma.app/Contents/Resources" "$@"
