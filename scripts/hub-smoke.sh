#!/bin/bash
# Desktop only. Uses an isolated TMPDIR so an existing hub is never affected.
# /bin/bash on purpose: Homebrew bash 5.3 was seen hanging on the heredoc below.
# Retains all fixtures and leaves the hub open for the manual checks below.
set -eu
BIN="${1:-./webview-cli}"
BIN="$(python3 -c 'import pathlib,sys; print(pathlib.Path(sys.argv[1]).resolve())' "$BIN")"
TMPDIR="$(mktemp -d /tmp/wvcli-desktop.XXXXXX)"
export TMPDIR
PAGE="$TMPDIR/page.html"
cat > "$PAGE" <<'HTML'
<!doctype html><meta charset="utf-8"><title>Hub smoke review</title>
<style>body{font:18px system-ui;padding:30px;color-scheme:light dark}input{font:inherit}</style>
<h1>Hub smoke review</h1><p>Type here, switch tabs, then return: <input placeholder="State survives switching"></p>
<p><a href="#anchor">Same-document anchor</a> · <a href="https://example.com">External link</a></p>
<button onclick="webkit.messageHandlers.complete.postMessage({choice:'approved'})">Send to agent</button>
<button onclick="throw new Error('hub smoke JS error')">Log JS error</button>
<div style="height:1200px"></div><h2 id="anchor">Anchor</h2>
<script>webkit.messageHandlers.ready.postMessage({})</script>
HTML
URL="file://$PAGE"
"$BIN" --tab --url "$URL" --session alpha --title "Alpha review" > "$TMPDIR/alpha.json" &
FIRST=$!
"$BIN" --tab --url "$URL" --session beta --title "Beta review" > "$TMPDIR/beta.json" &
SECOND=$!
sleep 2
pgrep -f 'webview-cli --hub' > "$TMPDIR/hub-pids.txt"
COUNT="$(wc -l < "$TMPDIR/hub-pids.txt")"
if [ "$COUNT" -ne 1 ]; then
  echo "FAIL: expected one hub process, found $COUNT (close other hubs before this smoke)."
  exit 1
fi
echo 'PASS: one hub process for two concurrent clients'
"$BIN" --tab --url "$URL#anchor" --session alpha --title "Alpha revised" > "$TMPDIR/reopen.json" &
REOPEN=$!
for attempt in {1..50}; do
  if ! kill -0 "$FIRST" 2>/dev/null; then
    break
  fi
  sleep 0.1
done
if kill -0 "$FIRST" 2>/dev/null; then
  echo "FAIL: replaced client did not exit within five seconds"
  exit 1
fi
set +e
wait "$FIRST"
CODE=$?
set -e
if [ "$CODE" -ne 1 ]; then
  echo "FAIL: replaced client exit was $CODE, expected 1"
  exit 1
fi
python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == {"status":"cancelled"}' "$TMPDIR/alpha.json"
echo 'PASS: same key, including fragment change, cancels the previous client'
kill "$SECOND"
set +e
wait "$SECOND"
set -e
sleep 1
pgrep -f 'webview-cli --hub' > "$TMPDIR/surviving-hub-pids.txt"
echo 'PASS: hub survived client death'
"$BIN" --tab --url "$URL" --session deadline --timeout 5 > "$TMPDIR/timeout.json" &
DEADLINE=$!
cat <<TEXT
Fixtures/results retained: $TMPDIR
Hub log: $TMPDIR/wvcli-$(id -u)/hub.log
Live reopened client: $REOPEN; timeout client: $DEADLINE
Manual checks:
1. Confirm one window, two review tabs plus deadline; beta becomes grey with ⌁ and a detached banner.
2. Type/scroll in alpha, switch using clicks, Cmd+1..9 and Ctrl+Tab / Ctrl+Shift+Tab; verify state survives.
3. Send alpha: exactly one completed result in reopen.json, exit 0; tab remains with ✓ and "Sent to alpha".
   Send again: no extra result. Beta submission is ignored and logged.
4. After five seconds deadline shows ⏱, stays readable, timeout.json has status timeout (exit 2).
5. Edit page.html, reopen alpha with the same command; check reload, updated title and front activation.
6. Check external link opens the browser, anchor stays inside, script/form navigation away is blocked.
   Trigger the error button and inspect [js-error] and [ready] in hub.log.
7. Check row truncation, hover/selected close buttons, system light/dark mode, Dock and Cmd+Tab.
   Escape must do nothing. Cmd+W closes only the selected tab and cancels its pending client (exit 1).
8. Close the last tab: hub exits and hub.sock disappears. Repeat startup, then window-close and Cmd+Q:
   all waiting clients get one cancelled result (exit 1), hub exits, socket disappears.
9. Repeat with an http(s) URL and first-client --width/--height; later sizes must not resize the hub.
TEXT
