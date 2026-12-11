#!/bin/bash
# new.sh <slug> [base-dir] [-] — create a self-contained explainer page dir and print its path.
# Copies kit.css + kit.js next to index.html so the folder works offline and can be shared as-is.
# index.html is the starter, or with a "-" argument the page read from stdin (one-call builds:
# new.sh my-slug - <<'HTML' ... HTML). The flag is explicit because agent shells often hand
# scripts an open, never-closed stdin pipe: reading it unasked would hang.
# A page on stdin never overwrites an existing index.html: that exits 1 (edit the page, or pick another slug).
set -euo pipefail
usage="usage: new.sh <slug> [base-dir] [-]"
stdin=0; pos=()
for a in "$@"; do if [ "$a" = - ]; then stdin=1; else pos+=("$a"); fi; done
slug="${pos[0]:-}"; [ -n "$slug" ] || { echo "$usage" >&2; exit 2; }
here="$(cd "$(dirname "$0")/.." && pwd)"
base="${pos[1]:-}"
[ -z "$base" ] && base="${EXPLAINER_DIR:-$HOME/explainers}"
dir="$base/$(date +%F)-$slug"
page=""
if [ "$stdin" = 1 ]; then
  [ -t 0 ] && { echo "new.sh: '-' reads the page from stdin, but stdin is a terminal" >&2; exit 2; }
  page="$(mktemp)"; trap 'rm -f "$page"' EXIT
  cat > "$page"
  [ -s "$page" ] || { echo "new.sh: '-' given but stdin was empty" >&2; exit 1; }
fi
if [ -e "$dir/index.html" ]; then
  if [ -n "$page" ]; then echo "exists: $dir (not overwritten; edit it, or pick another slug)" >&2; exit 1; fi
  echo "exists: $dir (edit it, or pick another slug)" >&2; echo "$dir"; exit 0
fi
mkdir -p "$dir"
cp "$here/assets/kit.css" "$here/assets/kit.js" "$dir/"
if [ -n "$page" ]; then cp "$page" "$dir/index.html"; else cp "$here/assets/starter.html" "$dir/index.html"; fi
echo "$dir"
