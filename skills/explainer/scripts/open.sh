#!/bin/bash
# open.sh <dir> [title] [width] [height] — show <dir>/index.html in webview-cli.
# With webview-cli >= 0.5 the page opens as a tab in the shared window (--tab), labelled with
# this agent session's name; older versions, or EXPLAINER_WINDOW=single, open a window of its own.
# Blocks until the page posts a result or its tab/window closes: run it in the background
# (Claude Code: run_in_background), so the session wakes when the user acts.
# Writes <dir>/result.json (one JSON line) and <dir>/stderr.log; prints the result on exit.
# Before opening, the previous turn (index.html + result.json) is kept in <dir>/turns/NNN/ and listed in
# <dir>/turns/turns.js, which Kit.turns renders; <dir>/.shown.html and <dir>/.opened record the page as last shown and when.
# EXPLAINER_GROUP is also written to <dir>/.group before the page opens (removed when unset), so a tool
# arranging the window can tell which group a waiting page asked for: the hub puts new waiting tabs in its inbox.
# Exit codes are webview-cli's: 0 completed (page posted a payload), 1 closed or replaced, 2 timeout, 3 error.
set -uo pipefail
dir="$(cd "${1:?usage: open.sh <dir> [title] [width] [height]}" && pwd)" || exit 3
title="${2:-}"; w="${3:-1100}"; h="${4:-860}"
command -v webview-cli >/dev/null || { echo "webview-cli not installed: brew install giannimassi/tap/webview-cli" >&2; exit 3; }

# Session label for the tab: explicit, then the Claude Code job name, then folder + short session id.
session="${EXPLAINER_SESSION:-}"
if [ -z "$session" ] && [ -n "${CLAUDE_JOB_DIR:-}" ] && [ -f "$CLAUDE_JOB_DIR/state.json" ]; then
  session="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1])).get("name") or "")' "$CLAUDE_JOB_DIR/state.json" 2>/dev/null)"
fi
if [ -z "$session" ]; then
  session="$(basename "$PWD")"; sid="${CLAUDE_CODE_SESSION_ID:-}"; [ -n "$sid" ] && session="$session ${sid:0:8}"
fi

# A page that asks the reader something belongs in the window's inbox: drop a requested group.
if [ -n "${EXPLAINER_GROUP:-}" ] && grep -qE 'Kit\.(review|feedback)\(' "$dir/index.html" 2>/dev/null; then
  echo "open.sh: ignoring EXPLAINER_GROUP=$EXPLAINER_GROUP: the page asks a question (Kit.review/Kit.feedback), so it goes to the inbox" >&2
  unset EXPLAINER_GROUP
fi
args=(--url "file://$dir/index.html" --timeout 0)
help="$(webview-cli --help 2>&1)"   # not piped into grep -q: SIGPIPE + pipefail would fail the check
if [ "${EXPLAINER_WINDOW:-tab}" != single ] && [[ "$help" == *--tab* ]]; then
  args+=(--tab --session "$session"); [ -n "$title" ] && args+=(--title "$title")   # else the hub shows the page <title>
  # Probe only for explicit opt-ins. Exit 1 with no hub still proves 0.6+ support;
  # an older binary's usage failure or an older running hub must ignore the vars.
  if [ "${EXPLAINER_SLOT:+x}" = x ] || { [ "${EXPLAINER_DISPLAY:+x}" = x ] && [ "$EXPLAINER_DISPLAY" = 1 ]; } || [ "${EXPLAINER_GROUP:+x}" = x ]; then
    version_reply="$(webview-cli hub version 2>&1)"
    version_rc=$?
    if [ "$version_rc" = 0 ] || { [ "$version_rc" = 1 ] && [[ "$version_reply" == *"no shared window is open"* ]]; }; then
      if [ "${EXPLAINER_SLOT:+x}" = x ]; then args+=(--slot "$EXPLAINER_SLOT"); fi
      if [ "${EXPLAINER_DISPLAY:-}" = 1 ]; then args+=(--display); fi
      if [ "${EXPLAINER_GROUP:+x}" = x ]; then args+=(--group "$EXPLAINER_GROUP"); fi
    else
      echo "webview-cli: ignored EXPLAINER_SLOT/EXPLAINER_DISPLAY/EXPLAINER_GROUP (requires a 0.6+ shared window hub)" >&2
    fi
  fi
else
  args+=(--title "${title:-Explainer}" --width "$w" --height "$h")
fi
if [ -n "${EXPLAINER_GROUP:-}" ]; then printf '%s\n' "$EXPLAINER_GROUP" > "$dir/.group"; else rm -f "$dir/.group"; fi
# Keep the previous turn (page + answer) in $dir/turns/ for Kit.turns; never blocks the open.
python3 -I "$(dirname "$0")/archive-turn.py" "$dir" || true
cp "$dir/index.html" "$dir/.shown.html" 2>/dev/null || true
date -u +%Y-%m-%dT%H:%M:%SZ > "$dir/.opened"
webview-cli "${args[@]}" > "$dir/result.json" 2> "$dir/stderr.log"
rc=$?
echo "exit=$rc result=$(cat "$dir/result.json")"
grep -h '\[js-error\]' "$dir/stderr.log" || true
exit $rc
