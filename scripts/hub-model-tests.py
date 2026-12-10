#!/usr/bin/env python3
"""Compile the actual shared window model with Foundation and CryptoKit only."""
from pathlib import Path
import subprocess
import tempfile

source = Path('src/main.swift').read_text()
model = source.partition('// MARK: - Shared window model')[2].partition('// MARK: - Shared window tabs')[0]
harness = r'''
precondition(hubKey(session: "s", slot: "main") == "s\0slot:main")
precondition(hubTabID("s\0slot:main").count == 16 && hubTabID("a") != hubTabID("b"))
precondition(hubTabID("x") == hubTabID("x"))
precondition(hubTabID("abc") == "ba7816bf8f01cfea")
precondition(hubTabID("") == "e3b0c44298fc1c14")
precondition(hubKey(session: "日本語", slot: "作業") == "日本語\0slot:作業")
let a = HubArrangement(json: ["pinned": ["p"], "inbox": "Needs you",
  "groups": [["label": "Needs you", "ids": ["b", "a"]], ["label": "Empty", "ids": []]]])!
precondition(hubLayout(order: ["a", "b", "p", "c"], arrangement: a, movedByUser: [], fixed: [:])
  == [.tab("p"), .header("Needs you"), .tab("b"), .tab("a"), .tab("c")])
precondition(hubLayout(order: ["a", "b"], arrangement: nil, movedByUser: [], fixed: [:]) == [.tab("a"), .tab("b")])
precondition(hubInsertIndex(rows: [.tab("p"), .header("Needs you"), .tab("b")], inbox: "Needs you") == 2)
precondition(hubInsertIndex(rows: [.tab("a")], inbox: nil) == 1)
precondition(HubArrangement(json: ["groups": "nope"]) == nil)
precondition(!hubSeen(selected: true, windowKey: false, windowVisible: true, miniaturized: false))
precondition(!hubSeen(selected: true, windowKey: true, windowVisible: true, miniaturized: true))
precondition(hubSeen(selected: true, windowKey: true, windowVisible: true, miniaturized: false))
let reversed = HubArrangement(json: ["groups": [["label": "G", "ids": ["c", "b", "a"]]]])!
precondition(hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: ["a"], fixed: ["a": 0])
  == [.tab("a"), .header("G"), .tab("c"), .tab("b")])

let empty = HubArrangement(json: [:])!
precondition(empty.pinned.isEmpty && empty.inbox == nil && empty.notes.isEmpty && empty.groups.isEmpty)
let notes = HubArrangement(json: ["notes": ["a": "Ready"]])!
precondition(notes.notes == ["a": "Ready"])
precondition(a.inbox == "Needs you" && a.groups.map { $0.label } == ["Needs you", "Empty"])
// Wrong container and element types must not become an empty arrangement.
for json: [String: Any] in [
    ["pinned": "a"], ["pinned": [1]], ["groups": ["G"]],
    ["groups": [["label": 1, "ids": ["a"]]]],
    ["groups": [["label": "G", "ids": [1]]]],
    ["groups": [["label": "G"]]]
] {
    precondition(HubArrangement(json: json) == nil)
}
// Unknown and repeated ids never create phantom or duplicate tabs or empty headers.
let duplicates = HubArrangement(json: ["pinned": ["missing", "b", "b"], "groups": [
    ["label": "Empty", "ids": ["missing", "b"]],
    ["label": "G", "ids": ["c", "c", "a"]],
    ["label": "Duplicate", "ids": ["a"]]
]])!
precondition(hubLayout(order: ["a", "b", "c", "d", "e"], arrangement: duplicates, movedByUser: [], fixed: [:])
  == [.tab("b"), .header("G"), .tab("c"), .tab("a"), .tab("d"), .tab("e")])
precondition(hubLayout(order: [], arrangement: duplicates, movedByUser: ["missing"], fixed: ["missing": 0]).isEmpty)
precondition(hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: ["a", "b"], fixed: ["a": 0, "b": 2])
  == [.tab("a"), .header("G"), .tab("b"), .tab("c")])
let onlyMoved = HubArrangement(json: ["groups": [["label": "G", "ids": ["a"]]]])!
precondition(hubLayout(order: ["a", "b"], arrangement: onlyMoved, movedByUser: ["a"], fixed: ["a": 0])
  == [.tab("a"), .header("G"), .tab("b")])
precondition(hubLayout(order: ["a", "b"], arrangement: onlyMoved, movedByUser: ["a"], fixed: ["a": 1])
  == [.header("G"), .tab("a"), .tab("b")])
// Empty inbox membership is materialized in its declared position and survives layout.
var inbox = HubArrangement(json: ["pinned": ["p"], "inbox": "Needs you",
    "groups": [["label": "Needs you", "ids": []], ["label": "Later", "ids": ["a"]]]])!
precondition(hubLayout(order: ["p", "a"], arrangement: inbox, movedByUser: [], fixed: [:])
  == [.tab("p"), .header("Later"), .tab("a")])
inbox.place("d", in: inbox.inbox, first: true)
let arrived: [HubRow] = [.tab("p"), .header("Needs you"), .tab("d"), .header("Later"), .tab("a")]
precondition(hubLayout(order: ["p", "a", "d"], arrangement: inbox, movedByUser: [], fixed: [:]) == arrived)
precondition(hubInsertIndex(rows: arrived, inbox: inbox.inbox) == 2)
precondition(hubLayout(order: ["p", "d", "a"], arrangement: inbox, movedByUser: [], fixed: [:]) == arrived)
inbox.place("a", in: inbox.inbox, first: true)
precondition(inbox.groups[0].ids == ["a", "d"] && inbox.groups[1].ids.isEmpty)
precondition(hubLayout(order: ["p", "d", "a"], arrangement: inbox, movedByUser: [], fixed: [:])
  == [.tab("p"), .header("Needs you"), .tab("a"), .tab("d")])
// Drag membership replaces controller pin/group membership, without duplicates.
inbox.place("p", in: "Later")
precondition(inbox.pinned.isEmpty && inbox.groups[1].ids == ["p"])
inbox.place("p", in: nil)
precondition(inbox.groups.allSatisfy { !$0.ids.contains("p") })
// Exact controller example, followed by arrival and waiting slot reopen.
var example = HubArrangement(json: ["pinned": ["c"], "inbox": "Needs you",
    "notes": ["b": "why"], "groups": [["label": "Needs you", "ids": ["b"]],
                                     ["label": "Later", "ids": ["a"]]]])!
precondition(hubLayout(order: ["a", "b", "c"], arrangement: example, movedByUser: [], fixed: [:])
  == [.tab("c"), .header("Needs you"), .tab("b"), .header("Later"), .tab("a")])
example.place("d", in: example.inbox, first: true)
let withArrival = hubLayout(order: ["c", "b", "a", "d"], arrangement: example, movedByUser: [], fixed: [:])
precondition(withArrival == [.tab("c"), .header("Needs you"), .tab("d"), .tab("b"), .header("Later"), .tab("a")])
// Arrival must respect a tab already fixed by a human, even at the inbox top.
precondition(hubLayout(order: ["c", "b", "a", "d"], arrangement: example, movedByUser: ["b"], fixed: ["b": 2])
  == [.tab("c"), .header("Needs you"), .tab("b"), .tab("d"), .header("Later"), .tab("a")])
example.place("a", in: example.inbox, first: true)
precondition(hubLayout(order: ["c", "d", "b", "a"], arrangement: example, movedByUser: [], fixed: [:])
  == [.tab("c"), .header("Needs you"), .tab("a"), .tab("d"), .tab("b")])
// Inbox can be after another group or undeclared; it must persist in either case.
for declared in [true, false] {
    var lateInbox = HubArrangement(json: ["groups": [["label": "First", "ids": ["a"]]]])!
    if declared { lateInbox.groups.append(("Needs you", [])) }
    lateInbox.place("b", in: "Needs you", first: true)
    precondition(hubLayout(order: ["a", "b"], arrangement: lateInbox, movedByUser: [], fixed: [:])
      == [.header("First"), .tab("a"), .header("Needs you"), .tab("b")])
}
// A fixed entry without the user-moved flag does not override the controller.
precondition(hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: [], fixed: ["a": 0])
  == [.header("G"), .tab("c"), .tab("b"), .tab("a")])
precondition(hubLayout(order: ["a", "b"], arrangement: nil, movedByUser: ["a"], fixed: ["a": 1])
  == [.tab("b"), .tab("a")])
// Stale indices are clamped to the available rows.
precondition(hubLayout(order: ["a", "b"], arrangement: nil, movedByUser: ["a"], fixed: ["a": -1])
  == [.tab("a"), .tab("b")])
precondition(hubLayout(order: ["a", "b"], arrangement: nil, movedByUser: ["a"], fixed: ["a": Int.max])
  == [.tab("b"), .tab("a")])
precondition(hubInsertIndex(rows: [.tab("a")], inbox: "Missing") == 1)
precondition(hubInsertIndex(rows: [], inbox: "G") == 0)
precondition(hubInsertIndex(rows: [.header("G")], inbox: "G") == 1)
precondition(hubInsertIndex(rows: [.tab("G")], inbox: "G") == 1)
// Cover all combinations of selection, focus, visibility, and minimization.
for selected in [false, true] {
    for key in [false, true] {
        for visible in [false, true] {
            for miniaturized in [false, true] {
                precondition(hubSeen(selected: selected, windowKey: key, windowVisible: visible, miniaturized: miniaturized)
                  == (selected && key && visible && !miniaturized))
            }
        }
    }
}
print("PASS: shared window model")
'''
with tempfile.TemporaryDirectory(prefix='wvcli-model-', dir='/tmp') as directory:
    root = Path(directory)
    (root / 'main.swift').write_text('import Foundation\nimport CryptoKit\n' + model + harness)
    subprocess.run(['swiftc', '-O', '-module-cache-path', str(root / 'cache'), str(root / 'main.swift'), '-o', str(root / 'harness')], check=True)
    subprocess.run([str(root / 'harness')], check=True, timeout=15)
