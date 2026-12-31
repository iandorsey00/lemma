#!/bin/zsh
set -eu
cd "${0:A:h:h}"
out="${LOCAL_INTELLIGENCE_BUILD_DIR:-$PWD/.build}"
xcrun swiftc -swift-version 5 -target "$(uname -m)-apple-macosx14.0" -module-cache-path "$out/cache" -parse-as-library macOS/Controller.swift macOS/Appearance.swift scripts/Smoke.swift -o "$out/check"
sandbox=$(mktemp -d "$out/local-intelligence-test.XXXXXX")
HOME="$sandbox" "$out/check" "$out/Lemma.app/Contents/Resources" "$@"
