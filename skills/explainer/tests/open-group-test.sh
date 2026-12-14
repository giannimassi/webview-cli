#!/bin/bash
# open.sh: EXPLAINER_GROUP is passed for reply/status pages and dropped for pages that ask (Kit.review/Kit.feedback).
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; open="$here/../scripts/open.sh"
t="$(mktemp -d)"; trap 'rm -rf "$t"' EXIT
mkdir -p "$t/bin" "$t/page"
cat > "$t/bin/webview-cli" <<EOF
#!/bin/bash
case "\$1" in
  --help) echo "usage: --tab --slot --group --display" ;;
  hub) echo '{"type":"version","version":"0.6.4"}' ;;
  *) printf '%s\n' "\$@" > "$t/args"; echo '{"status":"cancelled"}'; exit 1 ;;
esac
EOF
chmod +x "$t/bin/webview-cli"
fail(){ echo "FAIL: open.sh group: $1"; exit 1; }
run(){ PATH="$t/bin:$PATH" EXPLAINER_SESSION=s EXPLAINER_SLOT=x EXPLAINER_GROUP="Waiting on others" "$open" "$t/page" >/dev/null 2>"$t/err"; }

echo '<html><script>Kit.reply("r")</script></html>' > "$t/page/index.html"; run
grep -qx -- '--group' "$t/args" && grep -qx 'Waiting on others' "$t/args" || fail "reply page keeps its group"
[ "$(cat "$t/page/.group")" = "Waiting on others" ] || fail "reply page records .group"

echo '<html><script>Kit.review("r",{items:[]})</script></html>' > "$t/page/index.html"; run
grep -qx -- '--group' "$t/args" && fail "review page must not pass --group"
[ -e "$t/page/.group" ] && fail "review page must not record .group"
grep -q 'ignoring EXPLAINER_GROUP' "$t/err" || fail "review page says why the group was dropped"

echo '<html><script>Kit.feedback("f",{})</script></html>' > "$t/page/index.html"; run
grep -qx -- '--group' "$t/args" && fail "feedback page must not pass --group"
echo "PASS: open.sh drops EXPLAINER_GROUP on pages that ask"
