#!/bin/bash
# new.sh <slug> [base-dir] — create a self-contained explainer page dir and print its path.
# Copies kit.css + kit.js next to index.html so the folder works offline and can be shared as-is.
set -euo pipefail
slug="${1:?usage: new.sh <slug> [base-dir]}"
here="$(cd "$(dirname "$0")/.." && pwd)"
base="${2:-}"
[ -z "$base" ] && base="${EXPLAINER_DIR:-$HOME/explainers}"
dir="$base/$(date +%F)-$slug"
[ -e "$dir/index.html" ] && { echo "exists: $dir (edit it, or pick another slug)" >&2; echo "$dir"; exit 0; }
mkdir -p "$dir"
cp "$here/assets/kit.css" "$here/assets/kit.js" "$dir/"
cp "$here/assets/starter.html" "$dir/index.html"
echo "$dir"
