#!/usr/bin/env python3
"""Compile the actual transport helpers with Foundation only, never AppKit.
The detached spawn launches this generated Foundation harness, not webview-cli.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(tempfile.mkdtemp(prefix='wvcli-transport-', dir='/tmp'))
import atexit, shutil
atexit.register(shutil.rmtree, root, ignore_errors=True)
source = Path('src/main.swift').read_text()
config = source[source.index('struct Config {'):source.index('func parseArgs()')]
helpers = source[source.index('// MARK: - Output Helpers'):source.index('// MARK: - Agent Scheme Handler')]
transport = source[source.index('// MARK: - Shared window transport'):source.index('// MARK: - Shared window model')]
slot_key = source[source.index('func hubKey(session: String, slot:'):source.index('func hubTabID(')]
harness = r'''
if CommandLine.arguments.contains("--hub") {
    var byte: UInt8 = 0
    precondition(read(STDIN_FILENO, &byte, 1) == 0)
    precondition(getsid(0) == getpid())
    print("detached child stdout")
    writeStderr("detached child stderr")
    exit(0)
}
let root = CommandLine.arguments[1]
precondition(hubKey(session: "日本語", url: URL(string: "https://example.com/a?q=1#b")!) == "日本語\0https://example.com/a?q=1")
precondition(hubDocument(URL(string: "file:///tmp/a%20b#c")!) == "file:///tmp/a%20b")
precondition(hubURL("https://example.com") != nil)
precondition(hubURL("file:///tmp/a") != nil)
precondition(hubURL("agent://host/a") == nil)
precondition(hubURL("https://") == nil)
let firstLock = hubLock(root)
precondition(firstLock >= 0)
precondition(hubLock(root) < 0)
close(firstLock)
let nextLock = hubLock(root)
precondition(nextLock >= 0)
close(nextLock)
var pair: [Int32] = [0, 0]
precondition(socketpair(AF_UNIX, SOCK_STREAM, 0, &pair) == 0)
let peer = HubPeer(pair[0])
let payload = String(repeating: "日本語✓", count: 10000)
peer.finish("completed", data: payload)
peer.finish("cancelled")
precondition(peer.finished)
let reply = hubReadLine(pair[1])!
precondition(reply["status"] as? String == "completed")
precondition(reply["data"] as? String == payload)
precondition(hubReadLine(pair[1]) == nil) // exactly one result, then EOF
close(pair[0]); close(pair[1])
// Live events and the terminal result must be serialized, with no interleaving or tail loss.
precondition(socketpair(AF_UNIX, SOCK_STREAM, 0, &pair) == 0)
let livePeer = HubPeer(pair[0])
for i in 0..<20 { livePeer.send(["type": "event", "data": ["i": i, "text": payload]]) }
livePeer.finish("cancelled")
livePeer.send(["type": "event", "data": "too late"])
let liveReader = HubFrameReader(pair[1])
for i in 0..<20 {
    let event = try! JSONSerialization.jsonObject(with: liveReader.next()!) as! [String: Any]
    precondition(event["type"] as? String == "event")
    let data = event["data"] as! [String: Any]
    precondition(data["i"] as? Int == i && data["text"] as? String == payload)
}
let final = try! JSONSerialization.jsonObject(with: liveReader.next()!) as! [String: Any]
precondition(final["status"] as? String == "cancelled")
precondition(liveReader.next() == nil)
close(pair[0]); close(pair[1])
// Coalesced frames retain all bytes; invalid JSON is a frame, not EOF.
precondition(socketpair(AF_UNIX, SOCK_STREAM, 0, &pair) == 0)
let streamFD = pair[0]
DispatchQueue.global().async {
    _ = hubWrite(streamFD, ["type": "open", "live": true])
    let invalid = Data("bad json\n".utf8)
    invalid.withUnsafeBytes { _ = Darwin.write(streamFD, $0.baseAddress!, $0.count) }
    _ = hubWrite(streamFD, ["type": "update", "data": NSNull()])
    shutdown(streamFD, SHUT_WR)
}
let streamReader = HubFrameReader(pair[1])
precondition((try! JSONSerialization.jsonObject(with: streamReader.next()!) as! [String: Any])["type"] as? String == "open")
precondition(String(data: streamReader.next()!, encoding: .utf8) == "bad json")
precondition((try! JSONSerialization.jsonObject(with: streamReader.next()!) as! [String: Any])["data"] is NSNull)
precondition(streamReader.next() == nil)
close(pair[0]); close(pair[1])
// Closed readers must never kill the process with SIGPIPE.
for _ in 0..<20 {
    let fd = hubSocket()
    let path = root + "/no-server.sock"
    _ = hubAddress(path) { Darwin.connect(fd, $0, $1) }
    precondition(!hubWrite(fd, ["type": "result", "status": "cancelled"]))
    close(fd)
}
try spawnHub(root)
let logPath = root + "/hub.log"
var detached = false
for _ in 0..<50 {
    usleep(100_000)
    let log = (try? String(contentsOfFile: logPath, encoding: .utf8)) ?? ""
    if log.contains("detached child stdout") && log.contains("detached child stderr") {
        detached = true; break
    }
}
precondition(detached)
print("PASS: native transport: URL keys, lock exclusion, large payload, one result, live stream ordering/framing, SIGPIPE, detached SETSID and stdio")
'''
(root / 'main.swift').write_text('import Foundation\nimport Darwin\n' + config + helpers + transport + slot_key + harness)
subprocess.run(['swiftc', '-O', '-module-cache-path', str(root / 'cache'), str(root / 'main.swift'), '-o', str(root / 'harness')], check=True)
subprocess.run([str(root / 'harness'), str(root)], check=True, timeout=15)
