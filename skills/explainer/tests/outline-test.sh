#!/bin/bash
# shot.sh prints the page outline (section id + h2) and marks static sections unchanged since the reader
# last saw the page (.shown.html), so a reopened page cannot silently keep a section about finished work.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; shot="$here/../scripts/shot.sh"
t="$(mktemp -d)"; trap 'rm -rf "$t"' EXIT
mkdir -p "$t/bin" "$t/page"
cat > "$t/bin/webview-cli" <<'EOF'
#!/bin/bash
case "$1" in --help) echo "usage: --snapshot" ;; *) echo '[ready]' >&2 ;; esac
EOF
chmod +x "$t/bin/webview-cli"
fail(){ echo "FAIL: shot.sh outline: $1"; printf '%s\n' "$out"; exit 1; }

cat > "$t/page/.shown.html" <<'EOF'
<section id="since"><h2>Since your last answer</h2><p>You picked go.</p></section>
<section id="google"><h2>Google: only the key is left</h2><ol><li>Add key</li></ol></section>
<section id="decide"><h2>What I need from you</h2><div id="review"></div></section>
<section id="turns"></section>
EOF
cat > "$t/page/index.html" <<'EOF'
<section id="since"><h2>Since your last answer</h2><p>Key saved; tests next.</p></section>
<section id="google"><h2>Google: only the key is left</h2><ol><li>Add key</li></ol></section>
<section id="decide"><h2>What I need from you</h2><div id="review"></div></section>
<section id="turns"></section>
EOF
out="$(PATH="$t/bin:$PATH" "$shot" "$t/page" 2>&1)"
grep -q '^  google  Google: only the key is left .*unchanged since the reader last saw it' <<<"$out" || fail "stale google section is marked"
grep -q '^  since .*Since your last answer$' <<<"$out" || fail "edited section is listed, unmarked"
grep -q '^  decide .*What I need from you$' <<<"$out" || fail "empty Kit mount point is listed, unmarked"
grep -q '^  turns' <<<"$out" && fail "turns section is left out"

rm "$t/page/.shown.html"
out="$(PATH="$t/bin:$PATH" "$shot" "$t/page" 2>&1)"
grep -q '^  google .*only the key is left$' <<<"$out" || fail "first open lists sections without marks"
echo "PASS: shot.sh outline lists sections and marks unchanged ones"
