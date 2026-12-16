#!/usr/bin/env bash
# Rebuilds holo/data.json from live sources. Read-only: it never writes to any remote.
# Usage: bash refresh.sh [out.json]   (default: data.json next to this script)
# Env (all optional, read-only scopes): HF_TOKEN, GITHUB_TOKEN, CLOUDFLARE_API_TOKEN.
# If CLOUDFLARE_API_TOKEN cannot read Zone Analytics, pass CF_SNAPSHOT=<raw graphql json>;
# the edge source is then labeled SNAPSHOT, never LIVE.
set -euo pipefail
CALLER_DIR="$PWD"
cd "$(dirname "$0")"
OUT="${1:-data.json}"
# A relative output path is relative to where the script was called from, not holo/.
if [ -n "${1:-}" ] && [ "${OUT#/}" = "$OUT" ]; then OUT="$CALLER_DIR/$OUT"; fi
TMP="$(mktemp)"
ARGS=(--out "$TMP")
if [ -n "${CF_SNAPSHOT:-}" ]; then ARGS+=(--cf-snapshot "$CF_SNAPSHOT"); fi
python3 collect.py "${ARGS[@]}"
python3 collect_github.py "$TMP"
python3 - "$TMP" <<'PY'
import json, re, sys
d = json.load(open(sys.argv[1]))
for k in ("hf", "pypi", "github"):
    s = d[k].get("status")
    if s not in ("ok", "partial"):
        sys.exit(f"refusing to publish: source {k} status {s}")
raw = open(sys.argv[1]).read()
if re.search(r"hf_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_|AKIA[0-9A-Z]{16}|xox[bp]-", raw):
    sys.exit("refusing to publish: token-like string in data.json")
print("ok", {k: d[k].get("status") for k in ("hf", "cloudflare", "pypi", "github")})
PY
mv "$TMP" "$OUT"
