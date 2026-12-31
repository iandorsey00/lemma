#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch" PYTHONDONTWRITEBYTECODE=1
unset LOCAL_INTELLIGENCE_LIVE
node --check trusted_phone/app.js
node --check phone/app.js
if [ "$(uname -s)" = Darwin ]; then
  export LOCAL_INTELLIGENCE_BUILD_DIR="$scratch/build"
  xcrun swiftc -swift-version 5 -module-cache-path "$scratch/cache" scripts/VerifyBrowser.swift -o "$scratch/verify-browser"
  export LEMMA_TEST_VERIFIER="$scratch/verify-browser"
  zsh scripts/build-mac.zsh
  zsh scripts/test-mac.zsh
  xcrun swiftc -swift-version 5 -parse-as-library -module-cache-path "$scratch/cache" scripts/SoftwareSmoke.swift -o "$scratch/software"
  "$scratch/software" "$PWD/trusted_phone"
fi
python3 -B -m unittest discover
