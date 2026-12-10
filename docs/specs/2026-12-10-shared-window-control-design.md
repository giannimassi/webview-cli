# Shared Window Control — Design

Status: **proposed**
Author: Gianni (brainstormed with Claude Opus 5.5)
Date: 2026-12-10

## Problem

Since v0.5.0, `--tab --session <name>` opens pages as tabs of one shared window. Agents use it as a
human-in-the-loop inbox: each agent opens a page, waits on the tab, and gets the human's answer back
as its result. That works well for one agent at a time. With many agents it breaks down:

1. **Nothing outside the window can see it.** There is no way to ask the hub which tabs are open,
   which ones are still waiting for the human, and which ones the human has already looked at.
2. **Order is arrival order.** Tabs are appended as they open. A controller (a script or another
   agent) that knows what matters most cannot reorder, group or pin them.
3. **One tab per URL.** The tab key is `session NUL url`. An agent that writes a new page for each
   question fills the sidebar with one tab per question, instead of keeping one tab per agent.
4. **Information-only pages look broken.** A page that only shows something (progress, a summary)
   has no client waiting on it. When the opener exits, the tab is marked detached and gets the
   banner "This session is no longer listening".
5. **Tabs only go away by hand.** There is no way to clear finished tabs without the human
   clicking x on each one.

## Goals

- A controller can **list** the tabs and their state.
- A controller can **arrange** the sidebar: order, named groups, pinned tabs.
- A controller can **close** finished tabs, and cannot close a waiting one by accident.
- An opener can **reuse one tab** across pages by giving it a stable slot name.
- An opener can open a **display-only** tab that returns at once and never shows the detached banner.
- The human can **drag** tabs in the sidebar, and a controller respects that.
- Everything is **backwards compatible**: 0.5.x clients and callers keep working unchanged.

## Non-goals

- **No ranking logic.** The hub doesn't decide what matters. A controller does, outside the hub.
- **No AI, no agent integration.** The hub knows nothing about which agent runtime opened a tab.
- **No live page yet.** Pushing updates into an open page, and sending page events out without
  ending the tab's result, is a separate design (see "Deferred").
- **Same machine only.** The socket stays per-user and local.

## Anti-goals

These would make the feature a failure even if it worked:

- **A controller can never answer for the human.** No command submits a result to a waiting client.
  The only way a waiting client gets `completed` is the human acting in that tab's page.
- **A controller can't silently cancel a waiting client.** Closing a waiting tab needs `force`.
- **No behaviour change for callers that never use the new commands.** A window nobody arranges
  looks and behaves exactly as in 0.5.4.

## Protocol additions

The socket protocol stays one JSON frame per connection, one reply, then close
(see `docs/protocol.md` › "Shared window socket protocol"). The hub dispatches on `type`.
Unknown fields are ignored. An older hub answers any non-`open` frame with
`{"type":"result","status":"error","message":"Invalid open request"}`.

### Version check

An older hub silently ignores fields it doesn't know. A `display` open would then wait forever on
an old hub. So a client that sends any new field first sends `{"type":"version"}` on its own
connection. A new hub replies `{"type":"version","version":"0.6.0","features":["slot","display","group","list","arrange","close"]}`.
An older hub replies with the "Invalid open request" error, and the client exits 3 with
"the shared window is running an older webview-cli; close the window once and retry". The hub is a
long-lived process, so after an upgrade the old hub keeps serving until its window is closed.
`webview-cli hub version` exposes the same check to scripts.

### Tab ids

Every tab gets an opaque `id`: the first 16 hex characters of SHA-256 over its key. Commands that
target tabs (`arrange`, `close`) take ids, so callers never handle the NUL-separated key.

### `open`: three optional fields

```json
{"type":"open","url":"file:///tmp/q/index.html","title":"Deploy?","session":"payments","timeout":0,
 "key":"payments\u0000slot:main","slot":"main","display":false,"group":"Needs you"}
```

| Field | Effect |
|---|---|
| `slot` | A stable name for the tab within the session. The key becomes `session NUL "slot:" + slot` instead of `session NUL url`. Reopening the same slot with a different URL replaces the page in place. Validated like today's key. (A slot is chosen by the opener; a tab's `id`, below, is assigned by the hub. They are different things.) |
| `display` | `true` makes the tab display-only. The hub replies `{"type":"result","status":"shown"}` once the page has loaded, and the client exits 0 with `{"status":"shown"}`. A display tab has no waiting client: it never shows the detached banner, and `complete()` from its page is logged and ignored. |
| `group` | Group to place a new tab in, if that group exists. Ignored for an existing tab. |

Unchanged and documented: reopening a key whose client is still waiting cancels that client.
**A caller that reuses one tab must keep all its pending questions on one page.**

### `list`

```json
{"type":"list"}
```

Reply:

```json
{"type":"tabs","selected":"3f2a…","tabs":[
  {"id":"3f2a…","session":"payments","slot":"main","url":"file:///tmp/q/index.html","title":"Deploy?",
   "group":"Needs you","pinned":false,"state":"waiting","seen":false,"display":false,
   "movedByUser":false,"openedAt":"2026-12-10T12:05:00Z","updatedAt":"2026-12-10T12:05:00Z"}
]}
```

- `state`: `waiting` (a client is attached and no result yet), `completed`, `timeout`, `detached`,
  `shown` (display tab), `error`.
- `seen`: since its last open, the tab has been the selected tab while the window was key and
  visible (not minimised, not hidden). Today's `unread` flag is cleared on any selection, even
  with the window behind other apps; `seen` is stricter on purpose, because a controller closes
  seen tabs.
- `movedByUser`: the human dragged the tab since its last open (see "Dragging").
- Tabs are listed in sidebar order.

### `arrange`

```json
{"type":"arrange","pinned":["a1…"],"inbox":"Needs you","notes":{"9c0d…":"PR merged elsewhere; likely stale"},"groups":[
  {"label":"Needs you","ids":["3f2a…","9c0d…"]},
  {"label":"Waiting on others","ids":["77e1…"]}
]}
```

- Pinned tabs come first, in the given order, above every group. ⌘1 selects the first pinned tab.
- Groups follow, in the given order, each under a non-selectable header row with its label.
- Tabs not named in the frame keep their relative order in a trailing group with no header.
- `inbox` names the group that **new waiting tabs** land in, at its top, until the next `arrange`.
  That covers a new tab and a reopen that attaches a new waiting client (a slot asking its next
  question), unless the human dragged that tab. This keeps a fresh question visible right away
  without waiting for the controller. With no `inbox` (and always before the first `arrange`),
  new tabs are appended at the bottom and reopens stay in place, as today.
- `notes` sets a short line per tab, shown in the sidebar row under the title in place of the
  session name. Notes are cleared by the next `arrange` that omits them.
- A tab with `movedByUser: true` keeps the position the human gave it. `arrange` leaves it there
  until that tab is next opened.
- Reply: `{"type":"ok"}`, or `{"type":"error","message":…}` for unknown ids (the frame is
  applied for the known ones).

An `arrange` replaces the previous arrangement as a whole. Groups with no tabs show no header.

### `close`

```json
{"type":"close","ids":["77e1…"],"force":false}
```

- Closes each tab whose state is not `waiting`.
- A `waiting` tab is refused unless `force` is true. With `force`, its client gets `cancelled`,
  exactly as when the human clicks x.
- Reply: `{"type":"closed","closed":[…],"refused":[…],"unknown":[…]}`.
- Closing the last tab stops the hub, as today.

## Dragging

The sidebar accepts drag-to-reorder. A drop moves the tab, sets its `movedByUser`, and
puts it in the group it was dropped into. The flag clears when the tab is next opened (the opener
reopens it, or a display page is replaced). A controller reads the flag from `list` and works
around that tab.

## CLI

Client flags (with `--tab`):

```bash
webview-cli --url file:///tmp/q/index.html --tab --session payments --slot main
webview-cli --url file:///tmp/progress.html --tab --session payments --slot main --display
webview-cli --url file:///tmp/q/index.html --tab --session payments --group "Needs you"
```

Controller subcommands, each one frame and one reply:

```bash
webview-cli hub version                  # JSON reply on stdout
webview-cli hub list                     # JSON reply on stdout
webview-cli hub arrange < arrangement.json
webview-cli hub close <id>... [--force]
```

`hub` subcommands never start the hub: with no hub running, `list` prints `{"type":"tabs","tabs":[]}`
and `arrange`/`close` exit 1 with "no shared window is open".

Exit codes for `hub`: 0 on a reply, 1 on no hub, 3 on a malformed reply or an older hub.

## Security

The socket stays per-uid, in a 0700 directory. Any process of the same user could already open tabs;
`list` additionally exposes tab titles and URLs to the same user. No command can submit a result,
so the human's click remains the only path to a `completed` result.

## Compatibility

- 0.5.x clients send `open` frames without the new fields. They get exactly today's behaviour.
- Until a controller sends `arrange`, the window behaves as in 0.5.4, except that the sidebar accepts drags.
- A new client talking to an old hub fails clearly (see "Protocol additions").

## Testing

- Protocol: each frame type, unknown ids, a `force`-less close of a waiting tab (refused), a forced
  close (client gets `cancelled`), an older-hub reply.
- `slot` reuse: reopen with a new URL cancels the old waiting client; a waiting reopen moves to
  the `inbox` group's top once arranged, and stays in place before that.
- Version check: a new client against a 0.5.4 hub exits 3 with the restart message, and never
  sends `display` to it.
- `seen`: selecting a tab while the window is hidden or minimised leaves it unseen.
- `display`: the client returns `shown` and exits 0 after load; the opener exiting adds no banner;
  `complete()` from the page is ignored.
- `arrange`: pinned first, group headers, unnamed tabs trailing, `notes` shown and cleared, `inbox` placement of a new tab,
  `movedByUser` tabs left in place.
- Regression: a session that never sends the new frames sees 0.5.4 behaviour (open order, reload in
  place, detached banner on EOF, close cancels).

## Deferred

- **Live page:** page events out without ending the result, and updates pushed into an open page.
  Until then, a controller that needs a conversational page reopens it in place after each submit.
- **A bottom dock** in the window for a controller's own page.
- **Cross-machine** windows.
