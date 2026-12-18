#!/usr/bin/env python3
"""Desktop-only shared-window control smoke. Retains fixtures; never touches another hub."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import socket
import select
import subprocess
import sys
import tempfile
import time


def main():
    binary = str(Path(sys.argv[1]).resolve())
    root = Path(tempfile.mkdtemp(prefix="wvcli-control-", dir="/tmp"))
    env = dict(os.environ, TMPDIR=str(root))
    sockpath = root / f"wvcli-{os.getuid()}" / "hub.sock"
    # Keep well below Darwin sun_path so the hub cannot fall back to a shared dir.
    assert len(os.fsencode(sockpath)) < 104
    page = root / "page.html"
    page.write_text("<!doctype html><meta charset=utf-8><p>Static control smoke</p>")
    url = page.as_uri()
    log = (root / "process.log").open("w")
    hub = None
    clients = []
    connections = []
    failures = 0

    def connect(frame):
        conn = socket.socket(socket.AF_UNIX)
        connections.append(conn)
        conn.settimeout(5)
        conn.connect(str(sockpath))
        conn.sendall(json.dumps(frame).encode() + b"\n")
        return conn

    def read_reply(conn):
        data = bytearray()
        while not data.endswith(b"\n"):
            part = conn.recv(65536)
            assert part, "EOF before reply"
            data.extend(part)
            assert len(data) <= 4 * 1024 * 1024, "oversize reply"
        reply = json.loads(data)
        assert conn.recv(1) == b"", "reply connection did not close"
        conn.close()
        return reply

    def request(frame):
        return read_reply(connect(frame))

    def tabs():
        reply = request({"type": "list"})
        assert reply.get("type") == "tabs", reply
        return reply

    def until(check):
        deadline = time.monotonic() + 8
        while True:
            result = check()
            if result:
                return result
            assert time.monotonic() < deadline, "condition timed out"
            time.sleep(0.1)

    class SkipCase(Exception):
        pass

    def case(name, check):
        nonlocal failures
        try:
            check()
            print(f"PASS: {name}", flush=True)
        except SkipCase as exc:
            print(f"SKIP: {name}: {exc}", flush=True)
        except Exception as exc:
            failures += 1
            print(f"FAIL: {name}: {exc}", flush=True)

    def equal(actual, expected):
        assert actual == expected, f"{actual!r} != {expected!r}"

    def start_hub():
        # Direct child ownership is stronger than discovering a pid by process name.
        nonlocal hub
        hub = subprocess.Popen([binary, "--hub"], env=env, stdout=log, stderr=log)
        def hub_ready():
            assert hub.poll() is None, "hub exited before socket"
            return sockpath.exists()
        until(hub_ready)

    def close_and_assert_shutdown(ids, waiting=None):
        equal(request({"type": "close", "ids": ids, "force": True}),
              {"type": "closed", "closed": ids, "refused": [], "unknown": []})
        if waiting is not None:
            equal(read_reply(waiting), {"type": "result", "status": "cancelled"})
        hub.wait(timeout=8)
        equal(hub.returncode, 0)
        assert not sockpath.exists(), "last close left socket behind"

    try:
        start_hub()
        case("version", lambda: equal(request({"type": "version"}), {
            "type": "version", "version": "0.6.0",
            "features": ["slot", "display", "group", "live", "list", "arrange", "close", "update"]}))
        case("empty list", lambda: equal(tabs(), {"type": "tabs", "selected": None, "tabs": []}))
        for session in ("alpha", "beta"):
            clients.append(subprocess.Popen([binary, "--tab", "--url", url, "--session", session,
                                            "--title", session], env=env, stdout=log, stderr=log))
            until(lambda: len(tabs()["tabs"]) == len(clients))

        def list_case():
            reply = tabs()
            equal([t["session"] for t in reply["tabs"]], ["alpha", "beta"])
            equal(reply["selected"], hashlib.sha256(("alpha\0" + url).encode()).hexdigest()[:16])
            for tab, session in zip(reply["tabs"], ("alpha", "beta")):
                equal(set(tab), {"id", "session", "slot", "url", "title", "group", "pinned", "state",
                                 "seen", "display", "movedByUser", "openedAt", "updatedAt"})
                for key, value in {"id": hashlib.sha256((session + "\0" + url).encode()).hexdigest()[:16],
                                   "slot": None, "group": None, "pinned": False, "state": "waiting",
                                   "display": False, "movedByUser": False, "url": url, "title": session}.items():
                    equal(tab[key], value)
                assert isinstance(tab["seen"], bool)
                for field in ("openedAt", "updatedAt"):
                    assert tab[field].endswith("Z"), tab
                    datetime.datetime.fromisoformat(tab[field].replace("Z", "+00:00"))
                assert tab["updatedAt"] >= tab["openedAt"], tab
            equal(reply["tabs"][1]["seen"], False)
        case("list fields, ids and open order", list_case)
        invalid = {"type": "result", "status": "error", "message": "Invalid open request"}
        for name, frame in (("unknown type", {"type": "bogus"}), ("missing type invalid open", {}),
                            ("invalid open", {"type": "open"}), ("non-string type", {"type": 7})):
            case(name, lambda frame=frame: equal(request(frame), invalid))

        def live_case():
            live_page = root / "live.html"
            live_page.write_text("""<!doctype html><meta charset=utf-8><button id=end>Finish</button><script>
window.addEventListener('webview-cli:update', e => {
  window.webkit.messageHandlers.event.postMessage({echo:e.detail});
});
document.getElementById('end').onclick=()=>window.webkit.messageHandlers.complete.postMessage({done:true});
window.addEventListener('load',()=>window.webkit.messageHandlers.event.postMessage({hello:1}));
</script>""")
            proc = subprocess.Popen([binary, "--tab", "--url", live_page.as_uri(), "--session", "live",
                                     "--slot", "chat", "--live"], env=env, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=log, bufsize=0)
            clients.append(proc)
            def line():
                assert select.select([proc.stdout], [], [], 8)[0], "live stdout timed out"
                data = proc.stdout.readline()
                assert data, "live stdout EOF"
                return json.loads(data)
            equal(line(), {"event": {"hello": 1}})
            live_tab = next(t for t in tabs()["tabs"] if t["session"] == "live")
            update = subprocess.run([binary, "hub", "update", live_tab["id"]], input='{"x":1}',
                                    text=True, capture_output=True, env=env, timeout=8)
            equal(update.returncode, 0)
            equal(json.loads(update.stdout), {"type": "ok"})
            equal(line(), {"event": {"echo": {"x": 1}}})
            proc.stdin.write(b'null\n["stdin",true]\n')
            proc.stdin.flush()
            equal(line(), {"event": {"echo": None}})
            equal(line(), {"event": {"echo": ["stdin", True]}})
            proc.stdin.close()  # stdin EOF must leave the live connection attached.
            equal(request({"type": "update", "id": live_tab["id"], "data": 17}), {"type": "ok"})
            equal(line(), {"event": {"echo": 17}})
            normal = next(t for t in tabs()["tabs"] if t["session"] == "alpha")
            equal(request({"type": "update", "id": normal["id"], "data": {}}),
                  {"type": "error", "message": "not a live tab"})
            equal(request({"type": "update", "id": "missing", "data": None}),
                  {"type": "error", "message": "unknown id"})
            equal(request({"type": "close", "ids": [live_tab["id"]]}),
                  {"type": "closed", "closed": [], "refused": [live_tab["id"]], "unknown": []})
            equal(request({"type": "close", "ids": [live_tab["id"]], "force": True}),
                  {"type": "closed", "closed": [live_tab["id"]], "refused": [], "unknown": []})
            equal(line(), {"status": "cancelled"})
            proc.wait(timeout=8)
            equal(proc.returncode, 1)
            equal(proc.stdout.read(), b"")
        case("live CLI hello, controller and stdin updates, EOF, refusal and forced close", live_case)

        def invalid_page_json_case():
            invalid_page = root / "invalid-event.html"
            invalid_page.write_text("""<!doctype html><script>
window.addEventListener('load',()=>{
  window.webkit.messageHandlers.event.postMessage({at:new Date()});
  window.webkit.messageHandlers.event.postMessage({ok:1});
});
</script>""")
            proc = subprocess.Popen([binary, "--tab", "--url", invalid_page.as_uri(),
                                     "--session", "invalid-event", "--slot", "chat", "--live"],
                                    env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=log, bufsize=0)
            clients.append(proc)
            assert select.select([proc.stdout], [], [], 8)[0], "valid event timed out"
            equal(json.loads(proc.stdout.readline()), {"event": {"ok": 1}})
            equal(request({"type": "version"})["type"], "version")
            tab = next(t for t in tabs()["tabs"] if t["session"] == "invalid-event")
            equal(request({"type": "close", "ids": [tab["id"]], "force": True}),
                  {"type": "closed", "closed": [tab["id"]], "refused": [], "unknown": []})
            tail, _ = proc.communicate(timeout=8)
            equal([json.loads(line) for line in tail.splitlines()], [{"status": "cancelled"}])
            equal(proc.returncode, 1)
            until(lambda: "live event is invalid JSON" in (root / "process.log").read_text())

            invalid_page = root / "invalid-complete.html"
            invalid_page.write_text("<!doctype html><script>window.webkit.messageHandlers.complete.postMessage({at:new Date()})</script>")
            # Raw wire coverage checks the hub's result envelope including type.
            equal(request({"type": "open", "url": invalid_page.as_uri(), "title": "invalid-complete", "session": "invalid-complete",
                           "key": "invalid-complete\0" + invalid_page.as_uri(), "timeout": 0}),
                  {"type": "result", "status": "error", "message": "page result is not valid JSON"})
            equal(request({"type": "version"})["type"], "version")
            # CLI coverage checks the printed envelope and existing error exit code.
            for flags in [["--tab", "--session", "invalid-complete-cli"], []]:
                result = subprocess.run([binary, "--url", invalid_page.as_uri(), *flags],
                                        env=env, capture_output=True, text=True, timeout=8)
                equal(result.returncode, 3)
                equal([json.loads(line) for line in result.stdout.splitlines()],
                      [{"status": "error", "message": "page result is not valid JSON"}])
                equal(request({"type": "version"})["type"], "version")
            # Leave the window as later cases expect it: remove the finished invalid-* tabs.
            leftover = [t["id"] for t in tabs()["tabs"] if t["session"].startswith("invalid-complete")]
            equal(request({"type": "close", "ids": leftover, "force": True})["closed"], leftover)
        case("invalid page event/complete JSON cannot crash hub or single window", invalid_page_json_case)

        def live_edge_case():
            edge_page = root / "live-edge.html"
            edge_page.write_text("""<!doctype html><script>
window.addEventListener('load',()=>{
  const send=data=>window.webkit.messageHandlers.event.postMessage(data);
  send('a'.repeat(1048574)); // serialized string is exactly 1 MiB
  send('a'.repeat(1048575)); // oversized: must be dropped
  send({afterCap:true});
});
window.addEventListener('webview-cli:update',e=>{
  window.webkit.messageHandlers.event.postMessage({echo:e.detail});
  if(e.detail && e.detail.detachSoon)setTimeout(()=>window.webkit.messageHandlers.event.postMessage({late:true}),500);
});
</script>""")
            frame = {"type": "open", "url": edge_page.as_uri(), "session": "live-edge", "title": "Live edge",
                     "slot": "chat", "key": "live-edge\0slot:chat", "timeout": 0, "live": True}
            missing_slot = dict(frame, key="live-edge\0" + edge_page.as_uri())
            del missing_slot["slot"]
            equal(request(missing_slot), {"type": "result", "status": "error", "message": "live requires slot"})
            conn = connect(frame)
            # Updates coalesced with the initial open must survive document startup.
            conn.sendall(b'{"type":"update","data":{"early":true}}\n')
            stream = conn.makefile('rb')
            def event():
                return json.loads(stream.readline())
            equal(event(), {"type": "event", "data": 'a' * 1048574})
            equal(event(), {"type": "event", "data": {"afterCap": True}})
            equal(event(), {"type": "event", "data": {"echo": {"early": True}}})
            conn.sendall(b'bad json\n{"type":"complete","data":{}}\n{"type":"update"}\n' +
                         (json.dumps({"type": "update", "data": {"safe": 'quoted " text'}}) + '\n').encode())
            equal(event(), {"type": "event", "data": {"echo": {"safe": 'quoted " text'}}})
            tab = next(t for t in tabs()["tabs"] if t["session"] == "live-edge")
            # Reopen replaces the old attachment and resets live mode on a non-live reopen.
            replacement = connect(dict(frame, live=False, url=url))
            equal(event(), {"type": "result", "status": "replaced"})
            equal(stream.read(), b"")
            stream.close()
            conn.close()
            equal(request({"type": "update", "id": tab["id"], "data": {}}),
                  {"type": "error", "message": "not a live tab"})
            # Reattach live, then disconnect: detached tabs refuse controller updates.
            attached = connect(frame)
            equal(read_reply(replacement), {"type": "result", "status": "replaced"})
            attached_stream = attached.makefile('rb')
            equal(json.loads(attached_stream.readline())["type"], "event")
            equal(json.loads(attached_stream.readline()), {"type": "event", "data": {"afterCap": True}})
            tricky = {"detachSoon": True, "__proto__": {"keep": True}, "text": "quote \" slash \\ newline\n日本語"}
            equal(request({"type": "update", "id": tab["id"], "data": tricky}), {"type": "ok"})
            equal(json.loads(attached_stream.readline()), {"type": "event", "data": {"echo": tricky}})
            attached_stream.close()
            attached.close()
            until(lambda: any(t["id"] == tab["id"] and t["state"] == "detached" for t in tabs()["tabs"]))
            equal(request({"type": "update", "id": tab["id"], "data": {}}),
                  {"type": "error", "message": "not a live tab"})
            until(lambda: "event on detached live tab" in (root / "process.log").read_text())
            assert "live event exceeds 1 MiB" in (root / "process.log").read_text()
            assert "malformed live update" in (root / "process.log").read_text()
            request({"type": "close", "ids": [tab["id"]], "force": True})
        case("live payload boundary, malformed updates, slot reuse and detachment", live_edge_case)

        def legacy_case():
            frame = {"url": url + "#legacy", "session": "beta", "title": "Legacy",
                     "key": "beta\0" + url, "timeout": 0}
            connect(frame)  # Keep the new waiting attachment alive.
            until(lambda: clients[1].poll() is not None)
            equal(clients[1].returncode, 1)
            reply = tabs()
            equal(len(reply["tabs"]), 2)
            equal(reply["tabs"][1]["title"], "Legacy")
            equal(reply["tabs"][1]["state"], "waiting")
            equal(reply["tabs"][1]["seen"], False)
            equal(reply["tabs"][1]["url"], url + "#legacy")
        case("legacy reopen cancels old client and preserves id/order", legacy_case)

        def detached_case():
            clients[0].terminate()
            clients[0].wait(timeout=5)
            until(lambda: tabs()["tabs"][0]["state"] == "detached")
        case("client EOF becomes detached", detached_case)

        def timeout_case():
            frame = {"type": "open", "url": url, "session": "deadline", "title": "Deadline",
                     "key": "deadline\0" + url, "timeout": 1}
            equal(request(frame), {"type": "result", "status": "timeout"})
            equal(tabs()["tabs"][-1]["state"], "timeout")
        case("timeout state", timeout_case)

        def error_case():
            missing = (root / "does-not-exist.html").as_uri()
            frame = {"type": "open", "url": missing, "session": "error", "title": "Error",
                     "key": "error\0" + missing, "timeout": 0}
            reply = request(frame)
            equal(reply.get("status"), "error")
            assert reply.get("message", "").startswith("Failed to load:"), reply
            equal(tabs()["tabs"][-1]["state"], "error")
        case("load error state", error_case)
        def slot_case():
            page_b = root / "page-b.html"
            page_b.write_text("<!doctype html><meta charset=utf-8><p>Page B</p>")
            args = [binary, "--tab", "--session", "slots", "--slot", "main"]
            first = subprocess.Popen([*args, "--url", url, "--title", "Page A", "--group", "Needs you"],
                                     env=env, stdout=subprocess.PIPE, stderr=log, text=True)
            clients.append(first)
            def slot_tab():
                return [t for t in tabs()["tabs"] if t["session"] == "slots"]
            until(lambda: len(slot_tab()) == 1)
            before = tabs()["tabs"]
            original = slot_tab()[0]
            second = subprocess.Popen([*args, "--url", page_b.as_uri(), "--title", "Page B",
                                       "--group", "Ignored"], env=env, stdout=log, stderr=log)
            clients.append(second)
            output, _ = first.communicate(timeout=5)
            equal(first.returncode, 1)
            equal(json.loads(output), {"status": "replaced"})
            until(lambda: slot_tab()[0]["url"] == page_b.as_uri())
            current = slot_tab()[0]
            equal(len(slot_tab()), 1)
            equal([t["id"] for t in tabs()["tabs"]], [t["id"] for t in before])
            for field in ["id", "openedAt", "group"]:
                equal(current[field], original[field])
            equal(current["id"], hashlib.sha256(b"slots\0slot:main").hexdigest()[:16])
            equal(current["slot"], "main")
            equal(current["group"], "Needs you")
            equal(current["title"], "Page B")
            equal(current["state"], "waiting")
        case("slot URL replacement ends waiter as replaced and retains id/order/group", slot_case)

        def display_case():
            display_page = root / "display.html"
            display_page.write_text("""<!doctype html><meta charset=utf-8><p>Display</p>
<script>
window.webkit.messageHandlers.complete.postMessage({early:true});
setTimeout(() => {
  document.title = document.getElementById('__wvcli_status') ? 'Unexpected banner' : 'Display healthy';
  window.webkit.messageHandlers.complete.postMessage({late:true});
}, 300);
</script>""")
            started = time.monotonic()
            client = subprocess.Popen([binary, "--tab", "--url", display_page.as_uri(),
                                       "--session", "display", "--display", "--group", "Information"],
                                      env=env, stdout=subprocess.PIPE, stderr=log, text=True)
            clients.append(client)
            output, _ = client.communicate(timeout=5)
            assert time.monotonic() - started < 5
            equal(client.returncode, 0)
            equal(json.loads(output), {"status": "shown"})
            # Give the opener EOF and delayed complete time to reach the hub.
            time.sleep(0.7)
            tab = next(t for t in tabs()["tabs"] if t["session"] == "display")
            equal(tab["state"], "shown")
            equal(tab["display"], True)
            equal(tab["title"], "Display healthy")
            equal(tab["slot"], None)
            equal(tab["group"], "Information")
            log_text = (root / "process.log").read_text()
            assert "[ignored] display\0" + display_page.as_uri() + " complete on display tab" in log_text
            # Reopen a static display slot as a normal waiter: display mode must reset.
            frame = {"type": "open", "url": url, "title": "Waiting again", "timeout": 0,
                     "key": "display-reopen\0slot:info", "session": "display-reopen", "slot": "info", "display": True}
            equal(request(frame), {"type": "result", "status": "shown"})
            frame["display"] = False
            conn = connect(frame)
            until(lambda: any(t["session"] == "display-reopen" and not t["display"] and t["state"] == "waiting"
                              for t in tabs()["tabs"]))
            conn.close()
            until(lambda: any(t["session"] == "display-reopen" and t["state"] == "detached"
                              for t in tabs()["tabs"]))
        case("display shown survives EOF/complete, and mode resets on reopen", display_case)

        def display_js_error_case():
            error_page = root / "display-js-error.html"
            error_page.write_text("""<!doctype html><meta charset=utf-8><p>Display JS error</p>
<script>throw new Error('display load failure');</script>""")
            error_url = error_page.as_uri()
            key = "display-js-error\0" + error_url
            client = subprocess.Popen([binary, "--tab", "--url", error_url,
                                       "--session", "display-js-error", "--display"],
                                      env=env, stdout=subprocess.PIPE, stderr=log, text=True)
            clients.append(client)
            output, _ = client.communicate(timeout=5)
            equal(client.returncode, 0)
            equal(json.loads(output), {"status": "shown"})
            def error_logged():
                return any(line.startswith("[js-error] " + key + " ")
                           for line in (root / "process.log").read_text().splitlines())
            until(error_logged)
            assert "[ignored] " + key + " complete on display tab" not in (root / "process.log").read_text()
        case("display JS error is logged and client still returns shown", display_js_error_case)

        def display_eof_case():
            frame = {"type": "open", "url": url, "title": "Early EOF", "session": "early-display",
                     "key": "early-display\0" + url, "timeout": 0, "display": True}
            conn = connect(frame)
            conn.close()
            until(lambda: any(t["session"] == "early-display" and t["state"] == "shown" for t in tabs()["tabs"]))
            time.sleep(0.2)
            equal(next(t for t in tabs()["tabs"] if t["session"] == "early-display")["state"], "shown")
        case("display opener EOF does not detach before load", display_eof_case)

        def display_error_case():
            missing = (root / "display-missing.html").as_uri()
            reply = request({"type": "open", "url": missing, "title": "Missing display", "session": "display-error",
                             "key": "display-error\0slot:info", "slot": "info", "display": True, "timeout": 0})
            equal(reply.get("status"), "error")
            assert reply.get("message", "").startswith("Failed to load:"), reply
            equal(next(t for t in tabs()["tabs"] if t["session"] == "display-error")["state"], "error")
        case("display load failure returns error", display_error_case)

        # Task 4 desktop coverage. Visual/manual checks after these requests:
        # - b's second sidebar line is "why" instead of its session; the next
        #   arrange omitting notes restores the session. Headers cannot be selected.
        # - Command-1 selects c; Ctrl-Tab cycles tabs, skipping all headers.
        # - Drag a tab using public.text, then arrange: it stays put, list reports
        #   movedByUser:true and the group above the drop. Reopen stays in place
        #   (no inbox move), clears the flag, then the next arrange may move it.
        # - With empty Needs you and Later [a,b], drag b just below Later, then
        #   open d: expect Needs you [d], Later [b,a]. Remove the inbox member:
        #   b must remain under Later. A moved-only section retains its header.
        # - Drop above the first header: list must report pinned:true, including
        #   after arrange. Also try end drops and offsets clamped after removals.
        # - SKIP automated close regressions I1/I2: no close request until Task 5.
        #   Manually close a row above a dragged tab before arrange: order stays.
        #   Pin/note/group a tab, close it, reopen its key without inbox: appended,
        #   unpinned, no stale note/group, and no jump on the next layout.
        def arrange_case():
            ids = {}
            opens = {}
            def open_waiting(name):
                opens[name] = opens.get(name, 0) + 1
                title = name + str(opens[name])
                frame = {"type": "open", "url": url, "title": title, "session": "arrange-" + name,
                         "key": "arrange-" + name + "\0slot:main", "slot": "main", "timeout": 0}
                conn = connect(frame)
                tab = until(lambda: next((t for t in tabs()["tabs"] if t["session"] == frame["session"] and t["title"] == title), None))
                ids[name] = tab["id"]
                return conn
            def order():
                return [t["id"] for t in tabs()["tabs"] if t["id"] in ids.values()]
            for name in ("a", "b", "c"):
                open_waiting(name)
            frame = {"type": "arrange", "pinned": [ids["c"]], "inbox": "Needs you",
                     "groups": [{"label": "Needs you", "ids": [ids["b"]]},
                                {"label": "Later", "ids": [ids["a"]]}], "notes": {ids["b"]: "why"}}
            equal(request(frame), {"type": "ok"})
            equal(order(), [ids[n] for n in ("c", "b", "a")])
            by_id = {t["id"]: t for t in tabs()["tabs"]}
            equal(by_id[ids["c"]]["pinned"], True)
            equal(by_id[ids["b"]]["group"], "Needs you")
            equal(by_id[ids["a"]]["group"], "Later")
            unknown = dict(frame, pinned=[ids["c"], "missing-pin"],
                           notes={"missing-note": "unknown"},
                           groups=[{"label": "Needs you", "ids": [ids["b"], "missing-group"]},
                                   {"label": "Later", "ids": [ids["a"]]}])
            equal(request(unknown), {"type": "error", "message": "unknown ids: missing-pin,missing-group,missing-note"})
            equal(order(), [ids[n] for n in ("c", "b", "a")])
            open_waiting("d")
            equal(order(), [ids[n] for n in ("c", "d", "b", "a")])
            open_waiting("a")
            equal(order(), [ids[n] for n in ("c", "a", "d", "b")])
            equal(next(t for t in tabs()["tabs"] if t["id"] == ids["a"])["group"], "Needs you")
            empty = {"type": "arrange", "pinned": [ids["c"]], "inbox": "Needs you",
                     "groups": [{"label": "Needs you", "ids": []},
                                {"label": "Later", "ids": [ids[n] for n in ("a", "d", "b")]}]}
            equal(request(empty), {"type": "ok"})
            open_waiting("e")
            equal(order(), [ids[n] for n in ("c", "e", "a", "d", "b")])
            equal(request(empty), {"type": "ok"})
            open_waiting("b")
            equal(order(), [ids[n] for n in ("c", "b", "a", "d", "e")])
            equal(request({"type": "arrange"}), {"type": "ok"})
            before = order()
            open_waiting("a")
            equal(order(), before)
            open_waiting("f")
            equal(order(), before + [ids["f"]])
            # A pinned display reopen has no inbox placement and retains its pin.
            equal(request({"type": "arrange", "pinned": [ids["c"]], "inbox": "Needs you",
                           "groups": [{"label": "Needs you", "ids": [ids["b"]]}]}), {"type": "ok"})
            before = order()
            equal(request({"type": "open", "url": url, "title": "Pinned display",
                           "session": "arrange-c", "key": "arrange-c\0slot:main",
                           "slot": "main", "timeout": 0, "display": True}),
                  {"type": "result", "status": "shown"})
            equal(order(), before)
            equal(next(t for t in tabs()["tabs"] if t["id"] == ids["c"])["pinned"], True)
        case("arrange pins/groups, partial error, inbox arrival and reopen", arrange_case)

        def close_case():
            client = subprocess.Popen([binary, "--tab", "--url", url, "--session", "close-waiting"],
                                      env=env, stdout=subprocess.PIPE, stderr=log, text=True)
            clients.append(client)
            waiting = until(lambda: next((t for t in tabs()["tabs"] if t["session"] == "close-waiting"), None))
            id = waiting["id"]
            equal(request({"type": "close", "ids": [id], "force": False}),
                  {"type": "closed", "closed": [], "refused": [id], "unknown": []})
            equal(client.poll(), None)
            equal(next(t for t in tabs()["tabs"] if t["id"] == id)["state"], "waiting")
            equal(request({"type": "close", "ids": ["missing-first", id, "missing-last"], "force": True}),
                  {"type": "closed", "closed": [id], "refused": [], "unknown": ["missing-first", "missing-last"]})
            output, _ = client.communicate(timeout=5)
            equal(client.returncode, 1)
            equal(json.loads(output), {"status": "cancelled"})
            assert all(t["id"] != id for t in tabs()["tabs"])
            # Synthetic page completion is a protocol fixture for the completed state.
            completed_page = root / "completed.html"
            completed_page.write_text("<!doctype html><script>window.webkit.messageHandlers.complete.postMessage({fixture:true})</script>")
            complete_url = completed_page.as_uri()
            equal(request({"type": "open", "url": complete_url, "title": "Completed", "session": "close-completed",
                           "key": "close-completed\0" + complete_url, "timeout": 0}),
                  {"type": "result", "status": "completed", "data": {"fixture": True}})
            completed = next(t for t in tabs()["tabs"] if t["session"] == "close-completed")
            equal(completed["state"], "completed")
            equal(request({"type": "close", "ids": [completed["id"]], "force": False}),
                  {"type": "closed", "closed": [completed["id"]], "refused": [], "unknown": []})
            for ids in [None, "not-an-array", [id, 7], [None]]:
                equal(request({"type": "close", "ids": ids}),
                      {"type": "error", "message": "Invalid close request"})
            equal(request({"type": "close"}), {"type": "error", "message": "Invalid close request"})
            equal(request({"type": "close", "ids": []}),
                  {"type": "closed", "closed": [], "refused": [], "unknown": []})
        case("close refusal, forced cancellation, completed close, unknown ids and validation", close_case)

        def cli_list_case():
            result = subprocess.run([binary, "hub", "list"], env=env, capture_output=True, text=True, timeout=8)
            equal(result.returncode, 0)
            equal(len(result.stdout.splitlines()), 1)
            equal(json.loads(result.stdout), tabs())
        case("hub list CLI equals raw list reply", cli_list_case)

        def invalid_slot_case():
            for slot, key in [("main", "invalid\0" + url), (7, "invalid\0" + url),
                              ("", "invalid\0slot:")]:
                equal(request({"type": "open", "url": url, "title": "Invalid", "session": "invalid",
                               "key": key, "slot": slot, "timeout": 0}), invalid)
        case("slot key, type and empty value validation", invalid_slot_case)

        def batch_last_close_case():
            ids = [t["id"] for t in tabs()["tabs"]]
            assert len(ids) >= 3, "batch regression requires several tabs"
            close_and_assert_shutdown(ids)
        case("one forced batch closes several tabs through the last and exits cleanly", batch_last_close_case)

        def background_selected_close_case():
            equal(hub.poll(), 0)
            assert not sockpath.exists(), "previous hub left socket behind"
            start_hub()
            waiters = []
            for name in ("selected", "unseen"):
                waiters.append(connect({"type": "open", "url": url, "title": name,
                                        "session": name, "key": name + "\0" + url, "timeout": 0}))
                until(lambda: len(tabs()["tabs"]) == len(waiters))
            before = tabs()
            selected, replacement = before["tabs"]
            equal(before["selected"], selected["id"])
            equal(replacement["seen"], False)

            # AppKit queries avoid System Events/Accessibility permissions. Activate
            # Finder and wait for focus to settle before exercising the controller.
            def appkit(script):
                result = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e",
                                         "ObjC.import('AppKit'); " + script],
                                        capture_output=True, text=True, timeout=5)
                equal(result.returncode, 0)
                return int(result.stdout.strip())
            if appkit("Number(ObjC.unwrap($.NSWorkspace.sharedWorkspace.frontmostApplication.bundleIdentifier) === 'com.apple.loginwindow');"):
                close_and_assert_shutdown([selected["id"], replacement["id"]])
                for waiter in waiters:
                    equal(read_reply(waiter), {"type": "result", "status": "cancelled"})
                raise SkipCase("screen locked")
            finder_pid = appkit("var finder = $.NSRunningApplication.runningApplicationsWithBundleIdentifier('com.apple.finder').firstObject; "
                                "finder.activateWithOptions(3); finder.processIdentifier;")
            def frontmost():
                return appkit("$.NSWorkspace.sharedWorkspace.frontmostApplication.processIdentifier;")
            until(lambda: frontmost() == finder_pid)
            assert finder_pid != hub.pid
            time.sleep(0.3)
            equal(frontmost(), finder_pid)
            equal(request({"type": "close", "ids": [selected["id"]], "force": True}),
                  {"type": "closed", "closed": [selected["id"]], "refused": [], "unknown": []})
            equal(read_reply(waiters[0]), {"type": "result", "status": "cancelled"})
            # Recheck after queued AppKit events as well as immediately after close.
            for _ in range(3):
                after = tabs()
                equal(after["selected"], replacement["id"])
                equal([t["id"] for t in after["tabs"]], [replacement["id"]])
                equal(after["tabs"][0]["seen"], False)
                equal(frontmost(), finder_pid)
                time.sleep(0.1)
            close_and_assert_shutdown([replacement["id"]], waiting=waiters[1])
        case("background selected close preserves unread replacement and frontmost app", background_selected_close_case)

        def single_last_close_case():
            # Start a fresh owned hub only after the previous hub fully shut down.
            equal(hub.poll(), 0)
            assert not sockpath.exists(), "previous hub left socket behind"
            start_hub()
            equal(tabs(), {"type": "tabs", "selected": None, "tabs": []})
            waiting = connect({"type": "open", "url": url, "title": "Last tab", "session": "close-last",
                               "key": "close-last\0" + url, "timeout": 0})
            last = until(lambda: tabs()["tabs"])
            equal(len(last), 1)
            equal(last[0]["state"], "waiting")
            close_and_assert_shutdown([last[0]["id"]], waiting=waiting)
        case("single-id forced close of the last tab exits cleanly", single_last_close_case)
    except Exception as exc:
        failures += 1
        print(f"FAIL: setup or transport: {exc}", flush=True)
    finally:
        # Close through the protocol first, including the last-tab reply/shutdown.
        if hub is not None and hub.poll() is None:
            try:
                ids = [t["id"] for t in tabs()["tabs"]]
                if ids:
                    close_and_assert_shutdown(ids)
            except Exception as exc:
                failures += 1
                print(f"FAIL: protocol teardown: {exc}", flush=True)
        for conn in connections:
            conn.close()
        if hub is not None:
            if hub.poll() is None:
                hub.terminate()
            try:
                hub.wait(timeout=8)
            except subprocess.TimeoutExpired:
                hub.kill()
                hub.wait()
        for client in clients:
            if client.poll() is None:
                client.terminate()
            try:
                client.wait(timeout=5)
            except subprocess.TimeoutExpired:
                client.kill()
                client.wait()
        log.close()
        print(f"Fixtures retained: {root}")
    return int(failures != 0)


if __name__ == "__main__":
    sys.exit(main())
