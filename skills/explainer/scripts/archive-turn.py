#!/usr/bin/env python3
"""archive-turn.py <dir>: before a page is reopened, keep its previous turn.

Copies the page as it was last shown (<dir>/.shown.html, written by open.sh) and
<dir>/result.json into <dir>/turns/NNN/ and rewrites <dir>/turns/turns.js
(window.TURNS=[...]) for Kit.turns. Runs only when the page was shown before, skips a
turn identical to the newest one, and
never fails the open: errors go to stderr and the exit code stays 0.
"""
import html, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path


def read(p):
    try:
        return p.read_bytes()
    except OSError:
        return b""


def result_fields(raw):
    try:
        res = json.loads(raw.decode("utf-8", "replace"))
        data = res.get("data") or {}
        if not isinstance(data, dict):
            data = {}
        status = res.get("status") if res.get("status") in ("completed", "cancelled") else "unknown"
    except (ValueError, AttributeError):
        return {"status": "unknown", "action": None, "decisions": {}, "labels": {}, "titles": {}, "notes": {}, "comment": ""}
    return {
        "status": status,
        "action": data.get("action"),
        "decisions": data.get("decisions") or {},
        "labels": data.get("labels") or {},
        "titles": data.get("titles") or {},
        "notes": {k: v for k, v in (data.get("notes") or {}).items() if v},
        "comment": data.get("comment") or "",
    }


def text_of(fragment):
    fragment = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", fragment)
    fragment = re.sub(r"(?i)</?(?:h[1-6]|p|div|li|ul|ol|br|section|tr|td|th)\b[^>]*>", " ", fragment)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def page_fields(page):
    s = page.decode("utf-8", "replace")
    m = re.search(r"<title>(.*?)</title>", s, re.S | re.I)
    since = re.search(r'<section[^>]*\bid=["\']since["\'][^>]*>(.*?)</section>', s, re.S | re.I)
    return (text_of(m.group(1)) if m else ""), (text_of(since.group(1)) if since else "")


def rewrite_assets(page):
    s = page.decode("utf-8", "replace")
    s = re.sub(r'(src|href)="(kit\.(?:js|css))"', r'\1="../../\2"', s)
    s = re.sub(r"""(?is)<script\b[^>]*\bsrc\s*=\s*["']?(?:\./)?turns/turns\.js["']?[^>]*>.*?</script\s*>""", "", s)
    return s.encode()


def main(d):
    # The page as it was shown: open.sh copies index.html to .shown.html at each open. The session
    # has usually rewritten index.html by now, so index.html is the NEXT page, not the one answered.
    opened = d / ".opened"
    page = read(d / ".shown.html")
    result = read(d / "result.json")
    if not page and result_fields(result)["status"] != "completed":
        return  # nothing shown before and nothing answered: nothing to keep
    # No .shown.html but an answer (a page first opened by an older open.sh, or a tab relaunched
    # outside open.sh): keep the answer; the page it answered is unknown, so none is archived.
    tdir = d / "turns"
    existing = sorted(p for p in tdir.glob("[0-9][0-9][0-9]") if p.is_dir()) if tdir.exists() else []
    if existing:
        last = existing[-1]
        if read(last / "source.html") == page and read(last / "result.json") == result:
            return
    n = int(existing[-1].name) + 1 if existing else 1
    tdir.mkdir(parents=True, exist_ok=True)
    while True:  # two opens at once must not share a turn folder
        out = tdir / f"{n:03d}"
        try:
            out.mkdir()
            break
        except FileExistsError:
            n += 1
    if page:
        (out / "source.html").write_bytes(page)
        (out / "index.html").write_bytes(rewrite_assets(page))
    (out / "result.json").write_bytes(result)
    when = d / (".shown.html" if page else "result.json")
    stamp = (opened.read_text().strip() if opened.exists() else "") or datetime.fromtimestamp(
        when.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (out / "opened").write_text(stamp + "\n")
    entries = []
    for p in sorted(x for x in tdir.glob("[0-9][0-9][0-9]") if x.is_dir()):
        title, since = page_fields(read(p / "source.html"))
        e = {"n": int(p.name), "openedAt": read(p / "opened").decode().strip(), "title": title,
             **result_fields(read(p / "result.json")), "since": since, "page": f"turns/{p.name}/index.html" if (p / "index.html").exists() else ""}
        entries.append(e)
    js = "window.TURNS=" + json.dumps(entries, ensure_ascii=False).replace("</", "<\\/") + ";\n"
    tmp = tdir / "turns.js.tmp"
    tmp.write_text(js)
    os.replace(tmp, tdir / "turns.js")


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except Exception as e:  # never block opening the page
        print(f"archive-turn: {e}", file=sys.stderr)
