#!/usr/bin/env bash
# Install the pinned offline Persian synthesizer into the static site.
set -euo pipefail
assets="$(cd "$(dirname "$0")/../assets" && pwd)"
assets="${1:-$assets}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl --fail --silent --show-error --location --retry 3 https://registry.npmjs.org/espeak-ng/-/espeak-ng-1.0.2.tgz -o "$tmp/runtime.tgz"
(cd "$tmp" && echo '01ba93df87f0e8deefd01803a64f299a42b8ded400a5b6673b1ae226b90abc05  runtime.tgz' | shasum -a 256 -c -)
tar -xzf "$tmp/runtime.tgz" -C "$tmp" package/dist package/LICENSE package/README.md
mkdir -p "$assets/course-voice-runtime"
cp "$tmp/package/dist/"* "$tmp/package/LICENSE" "$tmp/package/README.md" "$assets/course-voice-runtime/"
