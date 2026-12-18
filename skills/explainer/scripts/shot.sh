#!/bin/bash
# shot.sh <dir> [width] [height] [hash] — self-check: render <dir>/index.html, write the viewport to
# <dir>/shots/<width>[-hash].png, report JS errors and whether Kit.ready() ran.
# hash: "dark"/"light" forces a theme; any other value scrolls to that #anchor (screenshot one section).
# Headless: with a webview-cli that has --snapshot, the page renders offscreen in the same WebKit engine,
# nothing appears on screen and focus never moves. Older binaries fall back to a short-lived window
# captured with screencapture -l (the window only, never the screen). The PNG is downscaled to 1x (sips),
# with node on PATH each inline classic script is compiled so syntax errors print with their line, and the
# page outline is printed (section ids + h2s; sections unchanged since the last open are marked).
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

# Retina captures are 2x (1100 CSS px -> 2200 px), about 4x the image tokens to read back. Downscale to
# the CSS width. --resampleWidth, not -Z: -Z bounds the longest side, which is the height on narrow shots.
if [ -s "$out" ] && command -v sips >/dev/null; then
  pw="$(sips -g pixelWidth "$out" 2>/dev/null | awk '/pixelWidth/{print $2}')"
  if [ -n "$pw" ] && [ "$pw" -gt "$w" ]; then sips --resampleWidth "$w" "$out" >/dev/null 2>&1 || echo "sips: downscale failed, shot left at ${pw}px"; fi
fi

grep -q '\[ready\]' "$log" && echo "ready: yes" || echo "ready: NO (script did not reach Kit.ready(); check errors)"
grep '\[js-error\]' "$log" || echo "js-errors: none"
# WebKit reports a syntax error in a file:// page as "Script error. at :0". When node is available,
# compile each inline script to print the real message with its line in index.html.
if command -v node >/dev/null; then
  node - "$dir/index.html" <<'JS' || true
const fs = require('fs'), vm = require('vm'), file = process.argv[2], html = fs.readFileSync(file, 'utf8');
const re = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi; let m;
while ((m = re.exec(html))) {
  const attrs = m[1], type = (attrs.match(/\btype\s*=\s*["']?([^"'\s>]+)/i) || [])[1];
  if (/\bsrc\s*=/i.test(attrs) || (type && !/^(text|application)\/(javascript|ecmascript)$/i.test(type))) continue;
  const line = html.slice(0, m.index + m[0].indexOf('>') + 1).split('\n').length - 1;
  try { new vm.Script(m[2], {filename: 'index.html', lineOffset: line}); }
  catch (e) { const at = (e.stack.match(/index\.html:(\d+)/) || [])[1]; console.log(`syntax-error: index.html:${at || line + 1}: ${e.message}`); }
}
JS
fi
grep -i '"status":"error"' "$log" || true
rm -f "$log"

# Outline: every <section id> with its <h2>, so a session reopening a page sees each section the reader
# will see, including ones it did not touch. A section byte-identical to the one in .shown.html (the page
# as the reader last saw it, written by open.sh) is marked: splice-style edits leave stale sections there.
python3 -I - "$dir/index.html" "$dir/.shown.html" <<'PY' || true
import html, re, sys
def sections(path):
    try: src = open(path, encoding="utf-8", errors="replace").read()
    except OSError: return {}
    out = {}
    for m in re.finditer(r'<section\b[^>]*\bid\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</section>', src, re.S | re.I):
        out.setdefault(m.group(1), m.group(2))
    return out
now, shown = sections(sys.argv[1]), sections(sys.argv[2])
rows = [(i, b) for i, b in now.items() if i != "turns"]
if rows:
    print("sections (all shown to the reader; rewrite or delete any about work that is done):")
    w = max(len(i) for i, _ in rows)
    for i, body in rows:
        h = re.search(r'<h2\b[^>]*>(.*?)</h2>', body, re.S | re.I)
        title = " ".join(html.unescape(re.sub(r'<[^>]+>', '', h.group(1))).split()) if h else "(no h2)"
        text = re.sub(r'<[^>]+>', '', re.sub(r'<h2\b.*?</h2>', '', body, flags=re.S | re.I)).strip()
        # Only static text can go stale; an empty mount point (filled by Kit.*) is never marked.
        mark = "   [unchanged since the reader last saw it: still true?]" if text and shown.get(i) == body else ""
        print(f"  {i:<{w}}  {title}{mark}")
PY
