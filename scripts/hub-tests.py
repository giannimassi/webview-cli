#!/usr/bin/env python3
"""No AppKit: validate CLI and run real tab clients against a fake Unix hub.
Fixtures are retained so this harness never deletes files or touches a live hub.
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading

binary = str(Path(sys.argv[1] if len(sys.argv) > 1 else './webview-cli').resolve())
root = Path(tempfile.mkdtemp(prefix='wvcli-tests-', dir='/tmp'))
import atexit, shutil
atexit.register(shutil.rmtree, root, ignore_errors=True)


def run(args, env=None, input=None):
    return subprocess.run([binary, *args], env=env, input=input, capture_output=True, text=True, timeout=8)


for args in [ ['--tab', '--markdown', 'x'], ['--tab'], ['--tab', 'https://example.com'],
              ['--tab', '--a2ui'], ['--tab', '--editor'], ['--tab', '--folder'],
              ['--tab', '--url', 'https://example.com', '--markdown'] ]:
    p = run(args)
    assert p.returncode == 3, (args, p)
    assert json.loads(p.stdout) == {'status': 'error', 'message': '--tab requires --url'}
    assert len(p.stdout.splitlines()) == 1
help_result = run(['--help'])
assert help_result.returncode == 0
assert '--tab' in help_result.stderr and '--session' in help_result.stderr
assert 'Internal' in help_result.stderr
for text in ['hub version', 'hub list', 'hub arrange', 'hub close', 'hub update', 'never starts']:
    assert text in help_result.stderr, text
for url in ['agent://host/a', 'javascript:alert(1)', 'https://', 'nonsense', 'file://']:
    p = run(['--tab', '--url', url])
    assert p.returncode == 3 and json.loads(p.stdout)['status'] == 'error'
p = run(['--url', 'https://example.com', '--session', 'x'])
assert p.returncode == 3 and json.loads(p.stdout) == {'status': 'error', 'message': '--session requires --tab'}, p
print('PASS: tab mode validation, supported URL schemes, help (no GUI)', flush=True)

# Empty names must fail locally, without even a version/open connection.
temp = root / 'empty-names'
directory = temp / f'wvcli-{os.getuid()}'
directory.mkdir(parents=True, mode=0o700)
with socket.socket(socket.AF_UNIX) as server:
    server.bind(str(directory / 'hub.sock'))
    server.listen(2)
    for flag in ['--slot', '--group']:
        p = run(['--tab', '--url', 'https://example.com', flag, ''],
                dict(os.environ, TMPDIR=str(temp)))
        assert p.returncode == 3, (flag, p)
        assert json.loads(p.stdout) == {'status': 'error', 'message': flag + ' requires a non-empty value'}, p
        assert 'Usage:' in p.stderr, p
    import select
    assert not select.select([server], [], [], 0.2)[0], 'empty name contacted hub'
print('PASS: empty slot/group rejected with JSON and usage before any hub connection', flush=True)

# Per-case TMPDIR means tests cannot connect to the user's hub or spawn a real one.
cases = [
    ('completed', {'type': 'result', 'status': 'completed', 'data': {'choice': '✓', 'list': [1, None]}}, 0),
    ('scalar', {'type': 'result', 'status': 'completed', 'data': 'a\nquoted "value"'}, 0),
    ('null', {'type': 'result', 'status': 'completed', 'data': None}, 0),
    ('shown', {'type': 'result', 'status': 'shown'}, 0),
    ('cancelled', {'type': 'result', 'status': 'cancelled'}, 1),
    ('replaced', {'type': 'result', 'status': 'replaced'}, 1),
    ('timeout', {'type': 'result', 'status': 'timeout'}, 2),
    ('error', {'type': 'result', 'status': 'error', 'message': 'failed to load'}, 3),
    ('unknown', {'type': 'result', 'status': 'surprise'}, 3),
    ('bad-type', {'type': 'open', 'status': 'completed'}, 3),
    ('bad-json', b'not json\n', 3),
    ('eof', b'', 3),
    ('file-defaults', {'type': 'result', 'status': 'cancelled'}, 1),
]
for i, (name, result, code) in enumerate(cases):
    temp = root / str(i)
    directory = temp / f'wvcli-{os.getuid()}'
    directory.mkdir(parents=True, mode=0o700)
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(directory / 'hub.sock'))
    server.listen(1)
    received = []
    failures = []

    def serve():
        try:
            server.settimeout(8)
            connection, _ = server.accept()
            with connection:
                connection.settimeout(8)
                stream = connection.makefile('rb')
                received.append(json.loads(stream.readline()))
                payload = result if isinstance(result, bytes) else (json.dumps(result, ensure_ascii=False) + '\n').encode()
                # Fragment the frame, including inside UTF-8 codepoints.
                for byte in payload:
                    connection.sendall(bytes([byte]))
        except Exception as error:
            failures.append(error)
        finally:
            server.close()

    thread = threading.Thread(target=serve)
    thread.start()
    # No reconnect wait: these fake hubs answer once, then go away for good.
    env = dict(os.environ, TMPDIR=str(temp), WEBVIEW_CLI_RECONNECT_SECONDS='0')
    session = 'agent "A" 日本語'
    args = ['--tab', '--url', 'https://example.com/path?q=1#fragment', '--session', session,
            '--title', 'Review', '--timeout', '17', '--width', '1200', '--height', '900']
    if name == 'file-defaults':
        args = ['--tab', '--url', 'file:///tmp/a%20b.html#part', '--timeout', '-1']
    p = run(args, env)
    thread.join(9)
    assert not thread.is_alive() and not failures, failures
    assert p.returncode == code, (name, p)
    assert len(p.stdout.splitlines()) == 1, (name, p)
    output = json.loads(p.stdout)
    if isinstance(result, dict) and result.get('type') == 'result' and result['status'] in ['completed', 'shown', 'cancelled', 'replaced', 'timeout', 'error']:
        assert output == {k: v for k, v in result.items() if k != 'type'}, (name, output)
    else:
        assert output['status'] == 'error', (name, output)
    request = received[0]
    expected = {'type': 'open', 'url': 'https://example.com/path?q=1#fragment',
                       'session': session, 'key': session + '\0https://example.com/path?q=1',
                       'title': 'Review', 'timeout': 17, 'width': 1200, 'height': 900}
    if name == 'file-defaults':
        default_session = Path.cwd().name
        expected = {'type': 'open', 'url': 'file:///tmp/a%20b.html#part', 'session': default_session,
                    'key': default_session + '\0file:///tmp/a%20b.html', 'title': 'webview-cli',
                    'timeout': 0, 'width': 1180, 'height': 860}
    assert request == expected, request
print('PASS: Unix client matrix: fragmented frames, Unicode, scalar/null data, all exits, malformed frames, EOF', flush=True)

# New flags require tab mode, including when another mode would otherwise return early.
for flag, value in [("--slot", ["main"]), ("--display", []), ("--group", ["Needs you"])]:
    for prefix in [[], ["--hub"], ["--url", "https://example.com"]]:
        p = run([*prefix, flag, *value])
        assert p.returncode == 3, (flag, p)
        assert json.loads(p.stdout) == {"status": "error", "message": flag + " requires --tab"}
    assert flag in help_result.stderr
    if value:
        for suffix in [[], ["--display"]]:
            p = run(["--tab", "--url", "https://example.com", flag, *suffix])
            assert p.returncode == 3 and json.loads(p.stdout) == {"status": "error", "message": flag + " requires a value"}

older = "the shared window is running an older webview-cli; close the window once and retry"
for name, flags, version in [
    ("all", ["--slot", "main 日本語", "--display", "--group", "Needs you"], {"type": "version"}),
    ("slot", ["--slot", "main"], {"type": "version"}),
    ("display", ["--display"], {"type": "version"}),
    ("group", ["--group", "Needs you"], {"type": "version"}),
    ("old", ["--display"], {"type": "result", "status": "error", "message": "Invalid open request"}),
    ("other", ["--slot", "main"], {"type": "ok"}),
    ("malformed", ["--group", "x"], None),
    ("version-eof", ["--display"], "eof"),
    ("silent", ["--display"], "silent"),
]:
    temp = root / ("flags-" + name)
    directory = temp / f"wvcli-{os.getuid()}"
    directory.mkdir(parents=True, mode=0o700)
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(directory / "hub.sock"))
    server.listen(2)
    received, failures = [], []
    supported = isinstance(version, dict) and version.get("type") == "version"

    def serve_flags():
        try:
            server.settimeout(8)
            for index in range(2 if supported else 1):
                connection, _ = server.accept()
                with connection:
                    connection.settimeout(7)
                    received.append(json.loads(connection.makefile("rb").readline()))
                    if index:
                        reply = {"type": "result", "status": "shown"}
                    else:
                        reply = version
                    if reply == "eof":
                        continue
                    if reply == "silent":
                        assert connection.recv(1) == b"", "preflight did not time out"
                        continue
                    payload = b"bad json\n" if reply is None else (json.dumps(reply) + "\n").encode()
                    connection.sendall(payload)
        except Exception as error:
            failures.append(error)
        finally:
            server.close()

    thread = threading.Thread(target=serve_flags)
    thread.start()
    p = run(["--tab", "--url", "https://example.com/a#part", "--session", "test", *flags],
            dict(os.environ, TMPDIR=str(temp)))
    thread.join(9)
    assert not thread.is_alive() and not failures, (name, failures)
    assert received[0] == {"type": "version"}, (name, received)
    if supported:
        assert p.returncode == 0 and json.loads(p.stdout) == {"status": "shown"}, (name, p)
        frame = received[1]
        slot = flags[flags.index("--slot") + 1] if "--slot" in flags else None
        assert frame["key"] == "test\0" + ("slot:" + slot if slot is not None else "https://example.com/a")
        for field in ["slot", "display", "group"]:
            flag = "--" + field
            if flag in flags:
                assert frame[field] == (True if field == "display" else flags[flags.index(flag) + 1]), frame
            else:
                assert field not in frame, frame
    else:
        assert p.returncode == 3 and json.loads(p.stdout) == {"status": "error", "message": older}, (name, p)
        assert len(received) == 1
print("PASS: new flags, separate version/open connections, old/malformed/silent hubs, shown exit", flush=True)

# Refuse unsafe preexisting directories rather than using or changing them.
for mode in [0o755, 0o777]:
    temp = root / f'unsafe-{mode}'
    directory = temp / f'wvcli-{os.getuid()}'
    directory.mkdir(parents=True)
    directory.chmod(mode)
    p = run(['--tab', '--url', 'file:///tmp/test.html'], dict(os.environ, TMPDIR=str(temp)))
    assert p.returncode == 3 and 'Unsafe hub directory' in json.loads(p.stdout)['message']
    assert directory.stat().st_mode & 0o777 == mode
symlink_temp = root / 'symlink'
symlink_temp.mkdir()
(symlink_temp / f'wvcli-{os.getuid()}').symlink_to(root / '0' / f'wvcli-{os.getuid()}')
p = run(['--tab', '--url', 'https://example.com'], dict(os.environ, TMPDIR=str(symlink_temp)))
assert p.returncode == 3 and 'Unsafe hub directory' in json.loads(p.stdout)['message']
print('PASS: unsafe directory modes and symlink rejected without starting AppKit', flush=True)

# Controller commands use exactly one connection, preserve reply bytes, and never start a hub.
controller_cases = [
    (["version"], None, {"type": "version"}, b'{ "type" : "version", "version":"0.6.0" }\n', 0),
    (["list"], None, {"type": "list"}, b'{"type":"tabs","selected":null,"tabs":[]}\n', 0),
    (["arrange"], '{"type":"open","groups":[],"notes":{"a":"日本語"}}',
     {"type": "arrange", "groups": [], "notes": {"a": "日本語"}}, b'{"type":"ok"}\n', 0),
    (["close", "b", "a"], None, {"type": "close", "ids": ["b", "a"], "force": False},
     b'{"type":"closed","closed":["b"],"refused":["a"],"unknown":[]}\n', 0),
    (["close", "--force", "a", "b"], None, {"type": "close", "ids": ["a", "b"], "force": True},
     b'{"type":"closed","closed":["a","b"],"refused":[],"unknown":[]}\n', 0),
    (["update", "a"], '[1,null,"日本語"]', {"type": "update", "id": "a", "data": [1, None, "日本語"]},
     b'{"type":"error","message":"not live"}\n', 1),
    (["update", "a"], 'null', {"type": "update", "id": "a", "data": None},
     b'{"type":"result","status":"error","message":"Invalid open request"}\n', 3),
    (["list"], None, {"type": "list"}, b'{"type":"error","message":"failure"}\n', 1),
]
controller_cases.append((["close", "a", "--force"], None,
                         {"type": "close", "ids": ["a"], "force": True}, b'{"type":"closed"}\n', 0))
for stdin in ['{"text":"日本語"}', 'true', '17', '"text"']:
    controller_cases.append((["update", "a"], stdin,
                             {"type": "update", "id": "a", "data": json.loads(stdin)}, b'{"type":"ok"}\n', 0))
for reply in [b'bad json\n', b'[]\n', b'{}\n', b'{"type":7}\n', b'{"type":""}\n', b'', b'{"type":"ok"}']:
    controller_cases.append((["list"], None, {"type": "list"}, reply, 3))
for index, (args, stdin, expected, reply, code) in enumerate(controller_cases):
    temp = root / ("control-" + str(index))
    directory = temp / f"wvcli-{os.getuid()}"
    directory.mkdir(parents=True, mode=0o700)
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(directory / "hub.sock"))
    server.listen(2)
    received, failures = [], []
    def serve_control():
        try:
            server.settimeout(8)
            connection, _ = server.accept()
            with connection:
                connection.settimeout(8)
                received.append(json.loads(connection.makefile("rb").readline()))
                for byte in reply:
                    connection.sendall(bytes([byte]))
            server.settimeout(0.1)
            try:
                extra, _ = server.accept()
                extra.close()
                failures.append("unexpected second connection")
            except socket.timeout:
                pass
        except Exception as error:
            failures.append(error)
        finally:
            server.close()
    thread = threading.Thread(target=serve_control)
    thread.start()
    p = run(["hub", *args], dict(os.environ, TMPDIR=str(temp)), stdin)
    thread.join(9)
    assert not thread.is_alive() and not failures, (args, failures)
    assert received == [expected], (args, received)
    assert p.returncode == code and len(p.stdout.splitlines()) == 1, (args, reply, p)
    if code != 3:
        assert p.stdout == reply.decode(), (args, p)
    elif b'Invalid open request' in reply:
        assert json.loads(p.stdout) == {"status": "error", "message": older}, p
    else:
        assert json.loads(p.stdout)["status"] == "error", p
print("PASS: hub command frames, stdin JSON, verbatim replies, error/older/malformed exits", flush=True)

for index, (args, stdin) in enumerate([
    ([], None), (["bogus"], None), (["version", "extra"], None), (["list", "--tab"], None),
    (["close"], None), (["close", "--force"], None), (["close", "a", "--bogus"], None),
    (["close", "a", "--force", "--force"], None), (["update"], None),
    (["update", "a", "b"], '{}'), (["update", "--force"], '{}'),
    (["arrange", "extra"], '{}'), (["arrange"], '[]'), (["arrange"], '{} {}'),
    (["arrange"], ''), (["update", "a"], 'bad json'),
]):
    temp = root / ("bad-control-" + str(index))
    temp.mkdir()
    p = run(["hub", *args], dict(os.environ, TMPDIR=str(temp)), stdin)
    assert p.returncode == 3 and json.loads(p.stdout)["status"] == "error", (args, p)
    assert "Usage: webview-cli hub" in p.stderr, (args, p)
    assert not list(temp.rglob("hub.sock")) and not list(temp.rglob("hub.log"))

for refused in [False, True]:
    for subcommand in ["list", "version", "arrange", "close", "update"]:
        temp = root / ("absent-" + str(refused) + subcommand)
        temp.mkdir()
        sockpath = temp / f"wvcli-{os.getuid()}" / "hub.sock"
        assert len(os.fsencode(sockpath)) < 104
        if refused:
            sockpath.parent.mkdir(mode=0o700)
            stale = socket.socket(socket.AF_UNIX)
            stale.bind(str(sockpath))
            stale.close()
        args = ["hub", subcommand] + (["a"] if subcommand in ["close", "update"] else [])
        p = run(args, dict(os.environ, TMPDIR=str(temp)), '{}')
        expected = ({"type": "tabs", "selected": None, "tabs": []} if subcommand == "list" else
                    {"status": "error", "message": "no shared window is open"})
        assert p.returncode == (0 if subcommand == "list" else 1), (args, p)
        assert json.loads(p.stdout) == expected and len(p.stdout.splitlines()) == 1, (args, p)
        assert not list(temp.rglob("hub.log")) and not list(temp.rglob("hub.lock")), args
        assert sockpath.exists() == refused, args
print("PASS: hub bad args and ENOENT/ECONNREFUSED matrix; no hub socket/log/lock created", flush=True)

# Live clients preserve coalesced/fragmented frames and forward JSON stdin lines.
assert '--live' in help_result.stderr
for flags, message in [(['--live'], '--live requires --tab'),
                        (['--tab', '--url', 'https://example.com', '--live'], '--live requires --slot'),
                        (['--tab', '--url', 'https://example.com', '--slot', 'x', '--live', '--display'], '--live cannot use --display')]:
    p = run(flags)
    assert p.returncode == 3 and json.loads(p.stdout)['message'] == message, p
for index, final in enumerate(['cancelled', 'completed', 'timeout', 'error']):
    temp = root / ('live-' + str(index))
    directory = temp / f'wvcli-{os.getuid()}'
    directory.mkdir(parents=True, mode=0o700)
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(directory / 'hub.sock'))
    server.listen(2)
    received, failures = [], []
    values = [{'x': 1}, None, ['日本語'], True, 17, 'text']
    def serve_live():
        try:
            server.settimeout(8)
            connection, _ = server.accept()
            with connection:
                assert json.loads(connection.makefile('rb').readline()) == {'type': 'version'}
                connection.sendall(b'{"type":"version"}\n')
            connection, _ = server.accept()
            with connection:
                connection.settimeout(8)
                stream = connection.makefile('rb')
                opened = json.loads(stream.readline())
                assert opened['live'] is True and opened['slot'] == 'chat', opened
                for _ in values:
                    received.append(json.loads(stream.readline()))
                events = [{'type': 'event', 'data': {'hello': 1}}, {'type': 'event', 'data': None}]
                payload = ''.join(json.dumps(f) + '\n' for f in [*events, {'type': 'result', 'status': final}]).encode()
                connection.sendall(payload[:7])
                connection.sendall(payload[7:])
        except Exception as error:
            failures.append(error)
        finally:
            server.close()
    thread = threading.Thread(target=serve_live)
    thread.start()
    p = run(['--tab', '--url', 'https://example.com', '--slot', 'chat', '--live'],
            dict(os.environ, TMPDIR=str(temp)), 'bad json\n' + '\n'.join(json.dumps(v) for v in values))
    thread.join(9)
    assert not thread.is_alive() and not failures, failures
    assert received == [{'type': 'update', 'data': v} for v in values], received
    assert [json.loads(line) for line in p.stdout.splitlines()] == [{'event': {'hello': 1}}, {'event': None}, {'status': final}], p
    assert p.returncode == {'cancelled': 1, 'completed': 0, 'timeout': 2, 'error': 3}[final], p
print('PASS: live validation, coalesced/fragmented events, scalar/null updates, malformed stdin, final exits', flush=True)

# Observe a flushed event while the result is withheld and stdin remains open/non-piped.
for mode in ['pipe-open', 'devnull', 'closed']:
    temp = root / ('live-flush-' + mode)
    directory = temp / f'wvcli-{os.getuid()}'
    directory.mkdir(parents=True, mode=0o700)
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(directory / 'hub.sock'))
    server.listen(2)
    observed = threading.Event()
    failures = []
    def serve_flush():
        try:
            server.settimeout(8)
            connection, _ = server.accept()
            with connection:
                assert json.loads(connection.makefile('rb').readline()) == {'type': 'version'}
                connection.sendall(b'{"type":"version"}\n')
            connection, _ = server.accept()
            with connection:
                assert json.loads(connection.makefile('rb').readline())['live'] is True
                connection.sendall(b'{"type":"event","data":"ready"}\n')
                assert observed.wait(5), 'event was not flushed before final result'
                connection.settimeout(0.3)
                try:
                    unexpected = connection.recv(1)
                except socket.timeout:
                    pass
                else:
                    raise AssertionError(('event echoed or client detached', unexpected))
                connection.sendall(b'{"type":"result","status":"cancelled"}\n')
        except Exception as error:
            failures.append(error)
        finally:
            server.close()
    thread = threading.Thread(target=serve_flush)
    thread.start()
    p = subprocess.Popen([binary, '--tab', '--url', 'https://example.com', '--slot', 'chat', '--live'],
                         env=dict(os.environ, TMPDIR=str(temp)),
                         stdin=subprocess.PIPE if mode == 'pipe-open' else subprocess.DEVNULL,
                         preexec_fn=(lambda: os.close(0)) if mode == 'closed' else None,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
    import select
    assert select.select([p.stdout], [], [], 5)[0], 'event not emitted while client waits'
    assert json.loads(p.stdout.readline()) == {'event': 'ready'}
    observed.set()
    assert select.select([p.stdout], [], [], 5)[0], 'result not emitted with stdin open'
    assert json.loads(p.stdout.readline()) == {'status': 'cancelled'}
    p.wait(timeout=5)
    assert p.returncode == 1 and p.stdout.read() == b''
    if p.stdin is not None:
        p.stdin.close()
    thread.join(9)
    assert not thread.is_alive() and not failures, failures
print('PASS: live event flush before result, closed/devnull/open stdin, no event echoes, final exit', flush=True)
# Non-terminal stdin includes regular files and Node-style socket pipes.
for mode in ['file', 'socket', 'tty']:
    master = slave = None
    if mode == 'tty':
        try:
            import pty
            master, slave = pty.openpty()
        except (ImportError, OSError) as error:
            print(f'SKIP: live tty stdin (pty.openpty unavailable: {error})', flush=True)
            continue
    temp = root / ('live-stdin-' + mode)
    directory = temp / f'wvcli-{os.getuid()}'
    directory.mkdir(parents=True, mode=0o700)
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(directory / 'hub.sock'))
    server.listen(2)
    received, failures = [], []
    values = [{'source': mode}, None, 17]
    payload = ''.join(json.dumps(value) + '\n' for value in values).encode()
    writer = None
    if mode == 'file':
        fixture = temp / 'updates.jsonl'
        fixture.write_bytes(payload)
        source = fixture.open('rb')
    elif mode == 'socket':
        source, writer = socket.socketpair()
        writer.sendall(payload)
        writer.shutdown(socket.SHUT_WR)
    else:
        source = slave
        os.write(master, payload)

    def serve_stdin():
        try:
            server.settimeout(8)
            connection, _ = server.accept()
            with connection:
                connection.settimeout(8)
                assert json.loads(connection.makefile('rb').readline()) == {'type': 'version'}
                connection.sendall(b'{"type":"version"}\n')
            connection, _ = server.accept()
            with connection:
                connection.settimeout(8)
                stream = connection.makefile('rb')
                assert json.loads(stream.readline())['live'] is True
                if mode == 'tty':
                    # No update bytes, even though the terminal has complete lines ready.
                    connection.settimeout(0.3)
                    try:
                        unexpected = connection.recv(1)
                    except socket.timeout:
                        pass
                    else:
                        raise AssertionError(('tty forwarded or detached', unexpected))
                else:
                    for _ in values:
                        received.append(json.loads(stream.readline()))
                    # EOF on either stdin source must leave the live socket attached.
                    connection.settimeout(0.3)
                    try:
                        unexpected = connection.recv(1)
                    except socket.timeout:
                        pass
                    else:
                        raise AssertionError(('stdin EOF detached or extra frame', unexpected))
                connection.sendall(b'{"type":"event","data":"still attached"}\n'
                                   b'{"type":"result","status":"cancelled"}\n')
        except Exception as error:
            failures.append(error)
        finally:
            server.close()

    thread = threading.Thread(target=serve_stdin)
    thread.start()
    try:
        p = subprocess.run([binary, '--tab', '--url', 'https://example.com', '--slot', 'chat', '--live'],
                           env=dict(os.environ, TMPDIR=str(temp)), stdin=source,
                           capture_output=True, text=True, timeout=10)
        thread.join(9)
        assert not thread.is_alive() and not failures, (mode, failures)
        assert received == ([] if mode == 'tty' else [{'type': 'update', 'data': v} for v in values]), received
        assert p.returncode == 1, (mode, p)
        assert [json.loads(line) for line in p.stdout.splitlines()] == [
            {'event': 'still attached'}, {'status': 'cancelled'}], (mode, p)
        notice = '[live] stdin is a terminal; updates come through hub update'
        assert p.stderr.splitlines() == ([notice] if mode == 'tty' else []), (mode, p)
    finally:
        if mode == 'tty':
            os.close(slave)
            os.close(master)
        else:
            source.close()
        if writer is not None:
            writer.close()
print('PASS: live regular-file/socket stdin forwards, EOF stays attached, tty skips with notice', flush=True)

# A hub that restarts (EOF, no result) is reconnected to, and the same open is re-sent with reattach.
temp = root / 'reconnect'
directory = temp / f'wvcli-{os.getuid()}'
directory.mkdir(parents=True, mode=0o700)
sock_path = str(directory / 'hub.sock')
received, failures = [], []

def serve_restart():
    try:
        for answer in [None, {'type': 'result', 'status': 'completed', 'data': {'after': 'restart'}}]:
            server = socket.socket(socket.AF_UNIX)
            server.bind(sock_path)
            server.listen(1)
            server.settimeout(8)
            connection, _ = server.accept()
            with connection:
                received.append(json.loads(connection.makefile('rb').readline()))
                if answer is not None:
                    connection.sendall((json.dumps(answer) + '\n').encode())
            server.close()
            os.unlink(sock_path)
            if answer is None:
                time.sleep(0.6)  # the restart gap: no socket at all
    except Exception as error:
        failures.append(error)

import time
thread = threading.Thread(target=serve_restart)
thread.start()
p = run(['--tab', '--url', 'https://example.com/r', '--session', 's'],
        dict(os.environ, TMPDIR=str(temp), WEBVIEW_CLI_RECONNECT_SECONDS='5'))
thread.join(9)
assert not thread.is_alive() and not failures, failures
assert p.returncode == 0, p
assert json.loads(p.stdout) == {'status': 'completed', 'data': {'after': 'restart'}}, p
assert len(received) == 2 and 'reattach' not in received[0] and received[1].pop('reattach') is True, received
assert received[0] == received[1], received
assert '[reconnected]' in p.stderr, p
print('PASS: client survives a hub restart: reconnects, re-sends the open with reattach, gets the answer', flush=True)

print('All hub non-GUI tests pass', flush=True)
