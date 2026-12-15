#!/usr/bin/env python3
"""Compile the actual shared window model with Foundation and CryptoKit only."""
from pathlib import Path
import subprocess
import tempfile

source = Path('src/main.swift').read_text()
model = source.partition('// MARK: - Shared window model')[2].partition('// MARK: - Shared window tabs')[0]
harness = r'''
// Mirror the coordinator: drop edits rows/membership, then synchronize visible order.
func dropAndSync(_ id: String, at row: Int, rows: inout [HubRow], arrangement: inout HubArrangement?) -> HubAnchor? {
    guard let anchor = hubDrop(id, at: row, rows: &rows, arrangement: &arrangement) else { return nil }
    if let current = arrangement { arrangement = hubSyncMembership(rows: rows, arrangement: current) }
    return anchor
}
func layoutAndSync(order: [String], arrangement: inout HubArrangement?, moved: Set<String>, fixed: [String: HubAnchor]) -> [HubRow] {
    let rows = hubLayout(order: order, arrangement: arrangement, movedByUser: moved, fixed: fixed)
    if let current = arrangement { arrangement = hubSyncMembership(rows: rows, arrangement: current) }
    return rows
}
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
// A waiting page that asked for a group keeps it on every reopen; otherwise it goes to the inbox.
precondition(hubWaitingGroup(display: false, requested: "Waiting on others", inbox: "Needs you", movedByUser: false) == "Waiting on others")
// Subframes (Kit.turns shows archived pages in an iframe) may load file pages inside the tab's folder only.
let tabPage = URL(string: "file:///p/2026-12-14-x/index.html")!
precondition(hubSubframeAllowed(URL(string: "file:///p/2026-12-14-x/turns/001/index.html")!, page: tabPage))
precondition(hubSubframeAllowed(URL(string: "file:///p/2026-12-14-x/other.html")!, page: tabPage))
precondition(!hubSubframeAllowed(URL(string: "file:///p/2026-12-14-x/turns/../../secret.html")!, page: tabPage))
precondition(!hubSubframeAllowed(URL(string: "file:///p/2026-12-14-xy/index.html")!, page: tabPage))
precondition(!hubSubframeAllowed(URL(string: "file:///p/other/index.html")!, page: tabPage))
precondition(!hubSubframeAllowed(URL(string: "https://example.com/")!, page: tabPage))
precondition(!hubSubframeAllowed(URL(string: "file:///p/2026-12-14-x/a.html")!, page: URL(string: "https://example.com/index.html")!))
precondition(hubWaitingGroup(display: false, requested: nil, inbox: "Needs you", movedByUser: false) == "Needs you")
precondition(hubWaitingGroup(display: false, requested: "", inbox: "Needs you", movedByUser: false) == "Needs you")
precondition(hubWaitingGroup(display: true, requested: "Results", inbox: "Needs you", movedByUser: false) == nil)
precondition(hubWaitingGroup(display: false, requested: "Results", inbox: "Needs you", movedByUser: true) == nil)
precondition(hubWaitingGroup(display: false, requested: nil, inbox: nil, movedByUser: false) == nil)
var utc = Calendar(identifier: .gregorian); utc.timeZone = TimeZone(identifier: "UTC")!
let noon = Date(timeIntervalSince1970: 1797249600) // 2026-12-14 12:00 UTC
precondition(hubPublishedLabel(noon.addingTimeInterval(-3300), now: noon, calendar: utc) == "11:05")
precondition(hubPublishedLabel(noon.addingTimeInterval(-2 * 86400), now: noon, calendar: utc) == "Dec 12 12:00")
precondition(HubArrangement(json: ["groups": "nope"]) == nil)
precondition(!hubSeen(selected: true, windowKey: false, windowVisible: true, miniaturized: false))
precondition(!hubSeen(selected: true, windowKey: true, windowVisible: true, miniaturized: true))
precondition(hubSeen(selected: true, windowKey: true, windowVisible: true, miniaturized: false))
let reversed = HubArrangement(json: ["groups": [["label": "G", "ids": ["c", "b", "a"]]]])!
precondition(hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: ["a"], fixed: ["a": HubAnchor(section: nil, offset: 0)])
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
precondition(hubLayout(order: [], arrangement: duplicates, movedByUser: ["missing"], fixed: ["missing": HubAnchor(section: nil, offset: 0)]).isEmpty)
precondition(hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: ["a", "b"], fixed: ["a": HubAnchor(section: nil, offset: 0), "b": HubAnchor(section: "G", offset: 0)])
  == [.tab("a"), .header("G"), .tab("b"), .tab("c")])
let onlyMoved = HubArrangement(json: ["groups": [["label": "G", "ids": ["a"]]]])!
precondition(hubLayout(order: ["a", "b"], arrangement: onlyMoved, movedByUser: ["a"], fixed: ["a": HubAnchor(section: nil, offset: 0)])
  == [.tab("a"), .tab("b")])
precondition(hubLayout(order: ["a", "b"], arrangement: onlyMoved, movedByUser: ["a"], fixed: ["a": HubAnchor(section: "G", offset: 0)])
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
// An inbox the arrangement never declared is created at the top, not after the last group.
var noInbox = HubArrangement(json: ["inbox": "Needs you", "groups": [["label": "Results", "ids": ["r"]], ["label": "Done", "ids": ["d"]]]])!
noInbox.place("w", in: noInbox.inbox, first: true)
precondition(noInbox.groups.map { $0.label } == ["Needs you", "Results", "Done"] && noInbox.groups[0].ids == ["w"])
precondition(hubLayout(order: ["r", "d", "w"], arrangement: noInbox, movedByUser: [], fixed: [:])
  == [.header("Needs you"), .tab("w"), .header("Results"), .tab("r"), .header("Done"), .tab("d")])
noInbox.place("x", in: "Later")
precondition(noInbox.groups.map { $0.label } == ["Needs you", "Results", "Done", "Later"])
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
precondition(hubLayout(order: ["c", "b", "a", "d"], arrangement: example, movedByUser: ["b"], fixed: ["b": HubAnchor(section: "Needs you", offset: 0)])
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
precondition(hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: [], fixed: ["a": HubAnchor(section: nil, offset: 0)])
  == [.header("G"), .tab("c"), .tab("b"), .tab("a")])
precondition(hubLayout(order: ["a", "b"], arrangement: nil, movedByUser: ["a"], fixed: ["a": HubAnchor(section: nil, offset: 1)])
  == [.tab("b"), .tab("a")])
// Stale offsets are clamped inside their section.
precondition(hubLayout(order: ["a", "b"], arrangement: nil, movedByUser: ["a"], fixed: ["a": HubAnchor(section: nil, offset: -1)])
  == [.tab("a"), .tab("b")])
precondition(hubLayout(order: ["a", "b"], arrangement: nil, movedByUser: ["a"], fixed: ["a": HubAnchor(section: nil, offset: Int.max)])
  == [.tab("b"), .tab("a")])
// Reviewer trace: a newly visible inbox header cannot steal a moved Later tab.
var trace = HubArrangement(json: ["inbox": "Needs you", "groups": [
    ["label": "Needs you", "ids": []], ["label": "Later", "ids": ["a", "b"]]
]])!
let dropped: [HubRow] = [.header("Later"), .tab("b"), .tab("a")]
let anchors = hubAnchors(rows: dropped)
precondition(anchors["b"] == HubAnchor(section: "Later", offset: 0))
trace.place("d", in: trace.inbox, first: true)
let traceResult: [HubRow] = [.header("Needs you"), .tab("d"), .header("Later"), .tab("b"), .tab("a")]
precondition(hubLayout(order: ["b", "a", "d"], arrangement: trace, movedByUser: ["b"], fixed: anchors) == traceResult)
trace.remove("d")
precondition(hubLayout(order: ["b", "a"], arrangement: trace, movedByUser: ["b"], fixed: anchors) == dropped)
// An anchor materializes an omitted section even if it has no ordinary members.
precondition(hubLayout(order: ["a", "b"], arrangement: empty, movedByUser: ["b"], fixed: anchors)
    == [.header("Later"), .tab("b"), .tab("a")])
for offset in [-1, 0, 1, Int.max] {
    let result = hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: ["a"],
                          fixed: ["a": HubAnchor(section: "G", offset: offset)])
    let expected: [HubRow] = offset <= 0 ? [.header("G"), .tab("a"), .tab("c"), .tab("b")] :
        offset == 1 ? [.header("G"), .tab("c"), .tab("a"), .tab("b")] :
                      [.header("G"), .tab("c"), .tab("b"), .tab("a")]
    precondition(result == expected)
}
// Removing the closed row before capturing anchors preserves pre-arrange order.
var closing: [HubRow] = [.tab("x"), .tab("m"), .tab("y")]
closing.removeAll { $0 == .tab("x") }
precondition(hubLayout(order: ["m", "y"], arrangement: nil, movedByUser: ["m"], fixed: hubAnchors(rows: closing))
    == [.tab("m"), .tab("y")])
let beforeArrange = HubArrangement(json: ["pinned": ["m"]])!
precondition(hubLayout(order: ["m", "y"], arrangement: beforeArrange, movedByUser: ["m"], fixed: hubAnchors(rows: closing))
    == [.tab("m"), .tab("y")])
// Multiple moved tabs retain their independent offsets in a section.
precondition(hubLayout(order: ["a", "b", "c"], arrangement: reversed, movedByUser: ["a", "b"],
    fixed: ["a": HubAnchor(section: "G", offset: 0), "b": HubAnchor(section: "G", offset: 2)])
    == [.header("G"), .tab("a"), .tab("c"), .tab("b")])
// A stored drop anchor remains usable after temporary section shrinkage.
let farAnchor = ["b": HubAnchor(section: "Later", offset: 2)]
precondition(hubLayout(order: ["b"], arrangement: empty, movedByUser: ["b"], fixed: farAnchor)
    == [.header("Later"), .tab("b")])
let grown = HubArrangement(json: ["groups": [["label": "Later", "ids": ["a", "c", "d"]]]])!
precondition(hubLayout(order: ["b", "a", "c", "d"], arrangement: grown, movedByUser: ["b"], fixed: farAnchor)
    == [.header("Later"), .tab("a"), .tab("c"), .tab("b"), .tab("d")])
// Close removes all membership occurrences and its note; reopening cannot inherit them.
var cleanup = HubArrangement(json: ["pinned": ["a", "a"], "notes": ["a": "old", "b": "keep"],
    "groups": [["label": "G", "ids": ["a", "b", "a"]]]])!
cleanup.remove("a")
precondition(cleanup.pinned.isEmpty && cleanup.notes == ["b": "keep"] && cleanup.groups[0].ids == ["b"])
precondition(hubLayout(order: ["b", "a"], arrangement: cleanup, movedByUser: [], fixed: [:])
    == [.header("G"), .tab("b"), .tab("a")])
// Round 2: pre-arrange drop -> reopen clears flag/anchor -> close x -> layout.
var noArrangement: HubArrangement? = nil
var preArrangeRows: [HubRow] = [.tab("x"), .tab("y"), .tab("z")]
precondition(dropAndSync("z", at: 1, rows: &preArrangeRows, arrangement: &noArrangement)
    == HubAnchor(section: nil, offset: 1))
precondition(noArrangement == nil && preArrangeRows == [.tab("x"), .tab("z"), .tab("y")])
precondition(hubLayout(order: ["x", "z", "y"], arrangement: noArrangement, movedByUser: [], fixed: [:]) == preArrangeRows)
precondition(hubLayout(order: ["z", "y"], arrangement: noArrangement, movedByUser: [], fixed: [:])
    == [.tab("z"), .tab("y")])
// Named and pinned sections retain the drop order after reopen clears reservations.
for named in [false, true] {
    var arranged: HubArrangement? = HubArrangement(json: named
        ? ["groups": [["label": "G", "ids": ["a", "b", "c"]]]]
        : ["pinned": ["a", "b", "c"]])!
    let prefix: [HubRow] = named ? [.header("G")] : []
    var dropRows = prefix + [.tab("a"), .tab("b"), .tab("c")]
    let dropAnchor = dropAndSync("c", at: prefix.count + 1, rows: &dropRows, arrangement: &arranged)!
    precondition(dropAnchor == HubAnchor(section: named ? "G" : nil, offset: 1))
    precondition((named ? arranged!.groups[0].ids : arranged!.pinned) == ["a", "c", "b"])
    precondition(hubLayout(order: ["a", "c", "b"], arrangement: arranged, movedByUser: ["c"], fixed: ["c": dropAnchor]) == dropRows)
    precondition(hubLayout(order: ["a", "c", "b"], arrangement: arranged, movedByUser: [], fixed: [:])
        == prefix + [.tab("a"), .tab("c"), .tab("b")])
    arranged!.remove("a")
    dropRows.removeAll { $0 == .tab("a") }
    precondition(hubLayout(order: ["c", "b"], arrangement: arranged, movedByUser: [], fixed: [:])
        == prefix + [.tab("c"), .tab("b")])
    // Downward drop to the section end, then to its start.
    precondition(dropAndSync("c", at: dropRows.count, rows: &dropRows, arrangement: &arranged) != nil)
    precondition((named ? arranged!.groups[0].ids : arranged!.pinned) == ["b", "c"])
    precondition(dropAndSync("c", at: prefix.count, rows: &dropRows, arrangement: &arranged) != nil)
    precondition((named ? arranged!.groups[0].ids : arranged!.pinned) == ["c", "b"])
}
// Cross-section sync orders members while excluding unclaimed trailing rows.
var cross: HubArrangement? = HubArrangement(json: ["pinned": ["c"], "notes": ["c": "keep"],
    "groups": [["label": "G", "ids": ["a", "b"]]]])!
var crossRows: [HubRow] = [.tab("c"), .header("G"), .tab("a"), .tab("b"), .tab("unclaimed")]
precondition(dropAndSync("c", at: crossRows.count, rows: &crossRows, arrangement: &cross)
    == HubAnchor(section: "G", offset: 3))
precondition(cross!.pinned.isEmpty && cross!.groups[0].ids == ["a", "b", "c"] && cross!.notes["c"] == "keep")
precondition(hubLayout(order: ["a", "b", "unclaimed", "c"], arrangement: cross, movedByUser: [], fixed: [:])
    == [.header("G"), .tab("a"), .tab("b"), .tab("c"), .tab("unclaimed")])
precondition(dropAndSync("c", at: 0, rows: &crossRows, arrangement: &cross) == HubAnchor(section: nil, offset: 0))
precondition(cross!.pinned == ["c"] && cross!.groups[0].ids == ["a", "b"])
let unchangedRows = crossRows
precondition(dropAndSync("missing", at: 0, rows: &crossRows, arrangement: &cross) == nil)
precondition(dropAndSync("c", at: -1, rows: &crossRows, arrangement: &cross) == nil)
precondition(dropAndSync("c", at: crossRows.count + 1, rows: &crossRows, arrangement: &cross) == nil)
precondition(crossRows == unchangedRows && cross!.pinned == ["c"])
// Round 3 pinned repro: pre-arrange z drop, arrange appends reserved z, then y drop.
var pinnedRepro: HubArrangement? = nil
var pinnedRows: [HubRow] = [.tab("x"), .tab("y"), .tab("z")]
let zAnchor = dropAndSync("z", at: 0, rows: &pinnedRows, arrangement: &pinnedRepro)!
precondition(pinnedRepro == nil && pinnedRows == [.tab("z"), .tab("x"), .tab("y")])
pinnedRepro = HubArrangement(json: ["pinned": ["x", "y", "z"]])!
// Match arrange's preservation of a moved tab's membership at its anchor section.
pinnedRepro!.place("z", in: nil)
pinnedRepro!.pinned.append("z")
pinnedRows = layoutAndSync(order: ["z", "x", "y"], arrangement: &pinnedRepro,
                           moved: ["z"], fixed: ["z": zAnchor])
precondition(pinnedRows == [.tab("z"), .tab("x"), .tab("y")])
precondition(pinnedRepro!.pinned == ["z", "x", "y"])
// Deferred repro: z's reopen clears its own reservation without moving it to the end.
precondition(hubLayout(order: ["z", "x", "y"], arrangement: pinnedRepro, movedByUser: [], fixed: [:])
    == [.tab("z"), .tab("x"), .tab("y")])
let yAnchor = dropAndSync("y", at: 1, rows: &pinnedRows, arrangement: &pinnedRepro)!
precondition(pinnedRows == [.tab("z"), .tab("y"), .tab("x")])
precondition(pinnedRepro!.pinned == ["z", "y", "x"])
pinnedRows = layoutAndSync(order: ["z", "y", "x"], arrangement: &pinnedRepro,
    moved: ["z", "y"], fixed: ["z": zAnchor, "y": yAnchor])
// y reopens while z remains reserved.
precondition(hubLayout(order: ["z", "y", "x"], arrangement: pinnedRepro,
    movedByUser: ["z"], fixed: ["z": zAnchor]) == [.tab("z"), .tab("y"), .tab("x")])
// Group repro: reserved r appears at the start despite being last in stored ids.
var groupRepro: HubArrangement? = HubArrangement(json: ["groups": [["label": "G", "ids": ["a", "b", "r"]]]])!
let rAnchor = HubAnchor(section: "G", offset: 0)
var groupRows = layoutAndSync(order: ["a", "b", "r", "c"], arrangement: &groupRepro,
    moved: ["r"], fixed: ["r": rAnchor])
precondition(groupRows == [.header("G"), .tab("r"), .tab("a"), .tab("b"), .tab("c")])
precondition(groupRepro!.groups[0].ids == ["r", "a", "b"])
let cAnchor = dropAndSync("c", at: 3, rows: &groupRows, arrangement: &groupRepro)!
precondition(groupRows == [.header("G"), .tab("r"), .tab("a"), .tab("c"), .tab("b")])
precondition(groupRepro!.groups[0].ids == ["r", "a", "c", "b"])
groupRows = layoutAndSync(order: ["r", "a", "c", "b"], arrangement: &groupRepro,
    moved: ["r", "c"], fixed: ["r": rAnchor, "c": cAnchor])
precondition(hubLayout(order: ["r", "a", "c", "b"], arrangement: groupRepro,
    movedByUser: ["r"], fixed: ["r": rAnchor])
    == [.header("G"), .tab("r"), .tab("a"), .tab("c"), .tab("b")])
// Sync only members; preserve hidden claims, notes, inbox, and empty groups.
let syncInput = HubArrangement(json: ["pinned": ["hidden", "p", "p"], "inbox": "Empty",
    "notes": ["p": "keep"], "groups": [["label": "G", "ids": ["b", "p", "a", "b"]],
                                       ["label": "Empty", "ids": []]]])!
let syncRows: [HubRow] = [.tab("p"), .tab("unclaimed"), .header("G"), .tab("a"), .tab("b"), .tab("trailing")]
let synced = hubSyncMembership(rows: syncRows, arrangement: syncInput)
precondition(synced.pinned == ["p", "hidden"] && synced.groups[0].ids == ["a", "b", "p"])
precondition(synced.groups[1].ids.isEmpty && synced.inbox == "Empty" && synced.notes == ["p": "keep"])
let twice = hubSyncMembership(rows: syncRows, arrangement: synced)
precondition(twice.pinned == synced.pinned && twice.groups[0].ids == synced.groups[0].ids)
// Both section types, every pair of reserved offsets, and each reopen subset.
for named in [false, true] {
    for first in 0...2 {
        for second in 0...2 where first != second {
            var matrix: HubArrangement? = HubArrangement(json: named
                ? ["groups": [["label": "G", "ids": ["a", "b", "c"]]]]
                : ["pinned": ["a", "b", "c"]])!
            let fixed = ["a": HubAnchor(section: named ? "G" : nil, offset: first),
                         "b": HubAnchor(section: named ? "G" : nil, offset: second)]
            let visible = layoutAndSync(order: ["a", "b", "c"], arrangement: &matrix, moved: ["a", "b"], fixed: fixed)
            let currentAnchors = hubAnchors(rows: visible)
            for remaining: Set<String> in [[], ["a"], ["b"], ["a", "b"]] {
                precondition(hubLayout(order: ["a", "b", "c"], arrangement: matrix,
                    movedByUser: remaining, fixed: currentAnchors) == visible)
            }
        }
    }
}
// Nil-section anchors win over controller group claims and stay above every header.
precondition(hubAnchors(rows: [.tab("p"), .header("G"), .tab("a")])["p"] == HubAnchor(section: nil, offset: 0))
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
