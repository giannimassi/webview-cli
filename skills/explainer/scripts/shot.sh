#!/bin/bash
# shot.sh <dir> [width] [height] [hash] — self-check: render <dir>/index.html, write the viewport to
# <dir>/shots/<width>[-hash].png, report JS errors and whether Kit.ready() ran.
# hash: "dark"/"light" forces a theme; any other value scrolls to that #anchor (screenshot one section).
# Headless: with a webview-cli that has --snapshot, the page renders offscreen in the same WebKit engine,
# nothing appears on screen and focus never moves. Older binaries fall back to a short-lived window
# captured with screencapture -l (the window only, never the screen).
set -uo pipefail
dir="$(cd "${1:?usage: shot.sh <dir> [width] [height] [dark|light|anchor]}" && pwd)" || exit 3
w="${2:-1100}"; h="${3:-860}"; hash="${4:-}"
url="file://$dir/index.html${hash:+#$hash}"
mkdir -p "$dir/shots"; log="$(mktemp)"
out="$dir/shots/$w${hash:+-$hash}.png"   # not a dot-file: screencapture refuses those
rm -f "$out"

# Read the help text whole: piping it into grep -q would SIGPIPE webview-cli and fail under pipefail.
help="$(webview-cli --help 2>&1 || true)"
if [[ "$help" == *--snapshot* ]]; then
  webview-cli --url "$url" --width "$w" --height "$h" --timeout 7 --snapshot "$out" >"$log" 2>&1
  [ -s "$out" ] && echo "shot: $out" || echo "no snapshot written (did the page load?)"
else
  webview-cli --url "$url" --title "explainer self-check" --width "$w" --height "$h" --timeout 7 >/dev/null 2>"$log" &
  pid=$!
  for _ in $(seq 1 30); do grep -q '\[ready\]' "$log" && break; sleep 0.2; done
  sleep 0.6   # let fonts and ResizeObserver redraws settle
  wid=$(grep -o '\[wid\] [0-9]*' "$log" | awk '{print $2}' | head -1)
  if [ -n "$wid" ]; then screencapture -x -o -l"$wid" "$out" && echo "shot: $out (window capture: upgrade webview-cli for headless shots)"; else echo "no window id (did the page load?)"; fi
  kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
fi

grep -q '\[ready\]' "$log" && echo "ready: yes" || echo "ready: NO (script did not reach Kit.ready(); check errors)"
grep '\[js-error\]' "$log" || echo "js-errors: none"
grep -i '"status":"error"' "$log" || true
rm -f "$log"
