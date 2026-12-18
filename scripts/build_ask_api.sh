#!/usr/bin/env bash
# Build the zip of the Ask API Lambda (T467): the handler modules plus the two stdlib-only files of
# `arena.llm` they use. boto3 is already in the Lambda Python runtime, so nothing is installed.
# Usage: scripts/build_ask_api.sh build/ask_api.zip
set -euo pipefail
out="${1:?usage: build_ask_api.sh <out.zip>}"
root="$(cd "$(dirname "$0")/.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
cp "$root"/apps/ask_api/{handler,guard,meter}.py "$stage"/
mkdir -p "$stage/arena/llm"
: > "$stage/arena/__init__.py"
: > "$stage/arena/llm/__init__.py"
cp "$root"/src/arena/llm/{client,bedrock_converse}.py "$stage/arena/llm/"
mkdir -p "$(dirname "$out")"
out_abs="$(cd "$(dirname "$out")" && pwd)/$(basename "$out")"
rm -f "$out_abs"
(cd "$stage" && python3 -m zipfile -c "$out_abs" .)
echo "wrote $out ($(wc -c < "$out_abs") bytes)"
