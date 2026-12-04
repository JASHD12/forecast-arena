#!/usr/bin/env bash
# Build the zip of the freshness watchdog Lambda (T490): one stdlib-only file (boto3 is in the runtime).
# Usage: scripts/build_watchdog.sh build/watchdog.zip
set -euo pipefail
out="${1:?usage: build_watchdog.sh <out.zip>}"
root="$(cd "$(dirname "$0")/.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
cp "$root"/apps/watchdog/handler.py "$stage"/
mkdir -p "$(dirname "$out")"
out_abs="$(cd "$(dirname "$out")" && pwd)/$(basename "$out")"
rm -f "$out_abs"
(cd "$stage" && python3 -m zipfile -c "$out_abs" .)
echo "wrote $out ($(wc -c < "$out_abs") bytes)"
