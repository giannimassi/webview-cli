#!/bin/bash
# open.sh <dir> [title] [width] [height] — show <dir>/index.html in a webview-cli window.
# Blocks until the window closes: run it in the background (Claude Code: run_in_background).
# Writes <dir>/result.json (one JSON line) and <dir>/stderr.log; prints both summaries on exit.
# Exit codes are webview-cli's: 0 completed (page posted a payload), 1 closed by the user, 2 timeout, 3 error.
set -uo pipefail
dir="$(cd "${1:?usage: open.sh <dir> [title] [width] [height]}" && pwd)" || exit 3
title="${2:-Explainer}"; w="${3:-1100}"; h="${4:-860}"
command -v webview-cli >/dev/null || { echo "webview-cli not installed: brew install giannimassi/tap/webview-cli" >&2; exit 3; }
webview-cli --url "file://$dir/index.html" --title "$title" --width "$w" --height "$h" --timeout 0 \
  > "$dir/result.json" 2> "$dir/stderr.log"
rc=$?
echo "exit=$rc result=$(cat "$dir/result.json")"
grep -h '\[js-error\]' "$dir/stderr.log" || true
exit $rc
