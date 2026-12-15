"""Tests for scripts/archive-turn.py: each reopen keeps the previous turn of a page."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "archive-turn.py"
checks = 0


def check(cond, label):
    global checks
    if not cond:
        print(f"FAIL: archive-turn: {label}")
        sys.exit(1)
    checks += 1


def run(d):
    r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(d)], capture_output=True, text=True)
    check(r.returncode == 0, f"exit 0 (got {r.returncode}: {r.stderr})")


def shown(d, stamp):
    """What open.sh does after archiving: remember the page as shown and when."""
    (d / ".shown.html").write_bytes((d / "index.html").read_bytes())
    (d / ".opened").write_text(stamp + "\n")


def turns(d):
    f = d / "turns" / "turns.js"
    if not f.exists():
        return []
    s = f.read_text().strip()
    check(s.startswith("window.TURNS=") and s.endswith(";"), "turns.js shape")
    return json.loads(s[len("window.TURNS="):-1])


PAGE = """<!doctype html><html><head><title>Pick a cooldown</title><link rel="stylesheet" href="kit.css"><script src='turns/turns.js' defer></script><script src="kit.js"></script></head>
<body><section id="since"><h2>Since your last answer</h2><p>You picked <b>A</b>; I built it.</p><script>var x=1</script></section></body></html>"""

with tempfile.TemporaryDirectory() as t:
    d = Path(t)
    (d / "index.html").write_text(PAGE)
    # (a) first open: nothing to archive
    run(d)
    check(not (d / "turns").exists(), "no archive before the page was ever opened")
    shown(d, "2026-12-14T10:00:00Z")
    # (b) answered
    res = {"status": "completed", "data": {"action": "apply", "decisions": {"c": "a"}, "labels": {"c": "Shared 15 min"},
           "titles": {"c": "Cooldown"}, "notes": {"c": "only <b>if</b> \"cheap\""}, "comment": "ok"}}
    (d / "result.json").write_text(json.dumps(res) + "\n")
    # the session rewrites the page before reopening: the archive must keep the page he SAW
    (d / "index.html").write_text(PAGE.replace("Pick a cooldown", "Building your pick"))
    run(d)
    ts = turns(d)
    check(len(ts) == 1, "one turn archived")
    check("Pick a cooldown" in (d / "turns" / "001" / "index.html").read_text(), "archived the page as shown, not the new one")
    t1 = ts[0]
    check(t1["n"] == 1 and t1["page"] == "turns/001/index.html", "numbering and page path")
    check(t1["status"] == "completed" and t1["action"] == "apply", "status and action")
    check(t1["notes"] == {"c": "only <b>if</b> \"cheap\""}, "note kept verbatim")
    check(t1["labels"] == {"c": "Shared 15 min"} and t1["titles"] == {"c": "Cooldown"}, "labels and titles")
    check(t1["comment"] == "ok" and t1["title"] == "Pick a cooldown", "comment and title")
    check(t1["openedAt"] == "2026-12-14T10:00:00Z", "openedAt from .opened")
    check(t1["since"] == "Since your last answer You picked A; I built it.", f"since text ({t1['since']!r})")
    # (e) asset paths rewritten for the archived copy
    arch = (d / "turns" / "001" / "index.html").read_text()
    check('src="../../kit.js"' in arch and 'href="../../kit.css"' in arch, "kit paths rewritten")
    check('turns/turns.js' not in arch, "archived copy does not load the live turns list")
    check((d / "turns" / "001" / "result.json").exists(), "result archived")
    # (c) open.sh ran again before he saw anything new: no duplicate turn
    run(d)
    check(len(turns(d)) == 1, "identical reopen adds no turn")
    (d / "turns" / "002").mkdir()  # a concurrent open already claimed 002

    # (d) garbage result: archived as unknown, no failure
    shown(d, "2026-12-14T11:00:00Z")  # "Building your pick" shown
    (d / "result.json").write_text("garbage")
    (d / "index.html").write_text(PAGE.replace("Pick a cooldown", "Third page"))
    run(d)
    ts = turns(d)
    check(ts[-1]["status"] == "unknown" and ts[-1]["n"] == 3, "garbage result archived as unknown")
    check(ts[-1]["title"] == "Building your pick" and ts[-1]["openedAt"] == "2026-12-14T11:00:00Z", "second turn is the second page shown")
    check(ts[-1]["page"] == "turns/003/index.html", "a claimed turn folder is skipped, not overwritten")

# (f) answered before open.sh kept .shown.html (a page first opened by an older open.sh, or a
# tab relaunched outside open.sh): the answer is kept even though the page it answered is not.
with tempfile.TemporaryDirectory() as t:
    d = Path(t)
    (d / "index.html").write_text(PAGE.replace("Pick a cooldown", "Next page"))
    (d / "result.json").write_text(json.dumps({"status": "completed", "data": {"action": "reply", "comment": "no news appear"}}))
    run(d)
    ts = turns(d)
    check(len(ts) == 1 and ts[0]["comment"] == "no news appear", "answer without .shown.html is kept")
    check(ts[0]["page"] == "" and not (d / "turns" / "001" / "index.html").exists(), "no page archived when the shown page is unknown")
    check(ts[0]["openedAt"] != "", "openedAt falls back to the answer's time")
    run(d)
    check(len(turns(d)) == 1, "identical reopen adds no turn (no page)")
with tempfile.TemporaryDirectory() as t:
    d = Path(t)
    (d / "index.html").write_text(PAGE)
    (d / "result.json").write_text('{"status":"cancelled"}')
    run(d)
    check(turns(d) == [], "no .shown.html and no answer: nothing archived")

print(f"PASS: archive-turn ({checks} checks)")
