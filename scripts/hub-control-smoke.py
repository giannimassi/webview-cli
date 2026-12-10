#!/usr/bin/env python3
"""Desktop-only Task 2 smoke. Retains fixtures; never touches another hub."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import socket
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

    def case(name, check):
        nonlocal failures
        try:
            check()
            print(f"PASS: {name}", flush=True)
        except Exception as exc:
            failures += 1
            print(f"FAIL: {name}: {exc}", flush=True)

    def equal(actual, expected):
        assert actual == expected, f"{actual!r} != {expected!r}"

    try:
        # Direct child ownership is stronger than discovering a pid by process name.
        hub = subprocess.Popen([binary, "--hub"], env=env, stdout=log, stderr=log)
        def hub_ready():
            assert hub.poll() is None, "hub exited before socket"
            return sockpath.exists()
        until(hub_ready)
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
    except Exception as exc:
        failures += 1
        print(f"FAIL: setup or transport: {exc}", flush=True)
    finally:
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
