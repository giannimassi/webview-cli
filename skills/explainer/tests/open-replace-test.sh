#!/bin/bash
# open.sh: a run replaced by a newer open of the same folder exits 0 with "replaced" and never writes
# result.json; only the current run publishes its answer; result.json is empty while a page waits.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; open="$here/../scripts/open.sh"
t="$(mktemp -d)"; trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$t"' EXIT
mkdir -p "$t/bin" "$t/page"
# Fake webview-cli: blocks until the test writes go.<open.sh pid> (the JSON line) and rc.<pid>.
# printf, not a heredoc: Homebrew bash 5.3 can block forever writing a heredoc through its pipe.
printf '%s\n' '#!/bin/bash' \
  'case "$1" in' \
  '  --help) echo "usage: --tab --slot --group --display"; exit 0 ;;' \
  "  hub) echo '{\"type\":\"version\",\"version\":\"0.6.10\"}'; exit 0 ;;" \
  'esac' \
  "t='$t'" \
  'touch "$t/started.$PPID"' \
  'while [ ! -f "$t/rc.$PPID" ]; do sleep 0.05; done' \
  'cat "$t/go.$PPID"; exit "$(cat "$t/rc.$PPID")"' > "$t/bin/webview-cli"
chmod +x "$t/bin/webview-cli"
echo '<html><script>Kit.review("r",{items:[]})</script></html>' > "$t/page/index.html"
fail(){ echo "FAIL: open.sh replace: $1"; exit 1; }
start(){ PATH="$t/bin:$PATH" EXPLAINER_SESSION=s EXPLAINER_SLOT=x "$open" "$t/page" > "$t/out.$1" 2>/dev/null & eval "$1=\$!"
  local n=0; until [ -f "$t/started.${!1}" ]; do n=$((n+1)); [ $n -gt 200 ] && fail "open.sh $1 never launched webview-cli"; sleep 0.05; done; }
answer(){ printf '%s\n' "$2" > "$t/go.$1"; echo "$3" > "$t/rc.$1"; }
finish(){ wait "$1"; }

# 1. New hub: A is replaced by B. A exits 0 with "replaced", leaves B's result.json alone; B's answer lands intact.
start A; start B
[ -s "$t/page/result.json" ] && fail "result.json must be empty while B waits"
answer "$A" '{"status":"replaced"}' 1; finish "$A"; rc=$?
[ "$rc" = 0 ] || fail "replaced run exits 0 (got $rc)"
grep -q '"replaced"' "$t/out.A" || fail "replaced run prints replaced"
[ -s "$t/page/result.json" ] && fail "replaced run must not write result.json"
ans='{"status":"completed","data":{"action":"apply","decisions":{"a":"yes"},"comment":"ok"}}'
answer "$B" "$ans" 0; finish "$B"; rc=$?
[ "$rc" = 0 ] && [ "$(cat "$t/page/result.json")" = "$ans" ] || fail "B's answer lands intact (rc=$rc, $(cat "$t/page/result.json"))"
ls "$t/page"/.result.* "$t/page"/.stderr.* >/dev/null 2>&1 && fail "temp files left behind"

# 2. Old hub (reports a replace as "cancelled"): a superseded run still exits 0 and writes nothing.
start C; start D
answer "$C" '{"status":"cancelled"}' 1; finish "$C"; rc=$?
[ "$rc" = 0 ] && grep -q '"replaced"' "$t/out.C" || fail "old-hub replace exits 0 as replaced (rc=$rc)"
[ -s "$t/page/result.json" ] && fail "old-hub replaced run must not write result.json"

# 3. The reader closes the current tab: exit 1, "cancelled" recorded.
answer "$D" '{"status":"cancelled"}' 1; finish "$D"; rc=$?
[ "$rc" = 1 ] && [ "$(cat "$t/page/result.json")" = '{"status":"cancelled"}' ] || fail "a real close exits 1 and is recorded (rc=$rc)"

# 4. The turn history keeps B's answer.
grep -q '"decisions": {"a": "yes"}\|"decisions":{"a":"yes"}' "$t/page/turns/turns.js" || fail "turns.js keeps B's answer"
echo "PASS: open.sh replace keeps result.json to the current run"
