# Protocol

The wire protocol `webview-cli` speaks with its parent process.

## Spawn model

`webview-cli` is a short-lived CLI. A parent process (shell script, AI agent, automation tool) spawns it with arguments, pipes data on stdin, reads result from stdout, checks exit code, and continues.

The binary **blocks** until the user interacts with the window, the window is closed, or the timeout fires. Shared-window mode uses a detached hub that lives until its last tab or window closes.

## Command-line arguments

```
webview-cli [--url <url>] [--a2ui] [--markdown] [--editor <path>] [options]

Options:
  --url <url>        URL to open (http/https/file/agent). Required unless --a2ui/--markdown/--editor.
  --a2ui             A2UI mode: read A2UI v0.8 JSONL from stdin and render.
  --markdown         Markdown mode: read markdown from stdin and render with optional review UI.
  --editor <path>    Editor mode: open a file or directory with a file tree, syntax
                     highlighting, markdown preview + link following. Edits save in place.
  --title <string>   Window title (default: "webview-cli")
  --width <int>      Window width in pixels (default: 1024)
  --height <int>     Window height in pixels (default: 768)
  --timeout <int>    Auto-close after N seconds. 0 = no timeout (default: 0).
  --comments         Enable comment UI (inline + doc-level). Used with --markdown or --editor. Default: false.
  --edits            Enable source editor tab. Requires --markdown. Default: false.
  --allow-html       Pass raw HTML through. Default strips <script>/<iframe>/handlers. Default: false.
  --help, -h         Show usage and exit.
```

**Note:** `--markdown`, `--a2ui`, `--editor`, and `--url` are mutually exclusive. Exactly one must be specified.

The shared window accepts `--tab` with `--session <name>`, plus `--slot <name>`, `--display`, `--live`, and `--group <label>`; the latter four require `--tab`. `--live` also requires a slot and cannot use display mode.

## Stdin protocol

### `--a2ui` mode

Feed A2UI v0.8 JSONL on stdin. Each line is one message. The stream is read to EOF before rendering, then all messages are applied in order. See [a2ui-subset.md](a2ui-subset.md) for supported components.

```bash
cat <<'EOF' | webview-cli --a2ui --timeout 120
{"surfaceUpdate":{"components":[{"id":"root","component":{"Text":{"text":{"literalString":"Hello"}}}}]}}
{"beginRendering":{"root":"root"}}
EOF
```

### `--markdown` mode

Feed markdown text on stdin. The markdown is parsed, rendered as HTML, and displayed in a window. Optional review features (comments, edits) can be enabled.

```bash
cat spec.md | webview-cli --markdown --comments --title "Review spec" --timeout 600
```

The markdown parser supports CommonMark core: headings, paragraphs, lists, emphasis, links, blockquotes, code blocks. HTML is stripped by default (removes `<script>`, `<iframe>`, `<object>`, event handler attributes, `javascript:` and `data:` URLs). Use `--allow-html` to pass raw HTML through.

When `--comments` is on, the rendered preview includes inline comment anchors on each block (paragraph, heading, list item, etc.). When `--edits` is on, the window shows a Preview tab (rendered markdown) and a Source tab (editable textarea with markdown source).

See [Markdown mode](#markdown-mode) below for the full interaction model and output shape.

### `--editor` mode

Opens `<path>` as a text editor. If `<path>` is a file, its parent directory becomes the tree root and the file is selected on launch. The window stays open; edits save to disk on `⌘S`. Closing the window exits with `cancelled` (no auto-save).

```bash
webview-cli --editor ./docs --title "Docs" --timeout 0
webview-cli --editor ./notes/spec.md --comments   # review flow: Submit returns JSON
```

All filesystem access is scoped to the resolved root — paths containing `../` or symlinks that resolve outside the root are rejected.

**File-I/O bridge.** The editor JS talks to the binary over a `fileOp` `WKScriptMessageHandler`: it posts `{id, op, path, content?}` and the binary replies via `window.__fileOpReply(id, <json>)`. `op` is one of `listDir` / `readFile` / `writeFile`. The same operations are driveable on **stdin** for scripting and tests — emit one `fileop` command and the binary prints the result to stdout and exits:

```bash
echo '{"type":"fileop","op":"listDir","path":""}'                       | webview-cli --editor ./docs --timeout 3
echo '{"type":"fileop","op":"readFile","path":"readme.md"}'             | webview-cli --editor ./docs --timeout 3
echo '{"type":"fileop","op":"writeFile","path":"a.txt","content":"hi"}' | webview-cli --editor ./docs --timeout 3
```

| `op` | Fields | Result `data` |
|------|--------|---------------|
| `listDir` | `path` (relative to root, `""` = root) | `{ok, path, entries:[{name, path, type:"dir"\|"file"}]}` — dirs first, dotfiles hidden |
| `readFile` | `path` | `{ok, path, content}` — UTF-8 only, 4MB cap; `{ok:false, binary:true}` otherwise |
| `writeFile` | `path`, `content` | `{ok, path}` (atomic write) |
| `listAll` | — | `{ok, files:[relpath...], truncated}` — flat recursive list for ⌘P (dotfiles + heavy build dirs skipped, capped at 5000) |
| `search` | `query` | `{ok, matches:[{path, line, text}], truncated}` — case-insensitive content grep for ⌘⇧F (text files <1MB, capped at 500 matches) |

Any escaping path returns `{ok:false, error:"path escapes root"}`; `listAll`/`search` only ever walk within the root. **Keyboard:** `⌘S` save, `⌘P` quick-open palette, `⌘⇧F` content search, `⌘↵` submit (comments mode). With `--comments`, the **Submit** action posts `{action:"submit", file, edited_text, comments}` through the standard `complete` bridge (see [Stdout contract](#stdout-contract)) and exits — identical in shape to `--markdown --comments`.

### `agent://` scheme (URL mode)

> **Not functional in `--url` mode (all releases).** The stdin command reader is only started in editor mode, so a `load` command sent with `--url agent://...` is never read and navigation fails with NSURLError -1100. For custom HTML, write files to a directory and use `--url file:///abs/path/index.html` (sibling assets and the `complete` bridge both work). The protocol below is kept for when the reader is wired up.

When using `--url`, you can pipe JSON commands on stdin to load in-process resources served via the `agent://` URL scheme. This lets an agent push arbitrary HTML/CSS/JS into the webview without an HTTP server.

```json
{"type":"load","resources":{"index.html":"<base64>","app.js":"<base64>"},"url":"agent://host/index.html"}
{"type":"close"}
```

| Command | Fields | Behavior |
|---------|--------|----------|
| `load` | `resources` (object mapping path → base64 content), optional `url` to navigate | Stores resources in the in-memory map served by `agent://host/<path>`. If `url` is present, navigates to it. |
| `close` | — | Programmatically cancel. Emits `{"status":"cancelled"}`, exit 1. |

All content is base64-encoded. MIME type is inferred from file extension (`.html`, `.js`, `.css`, `.json`, `.svg`, `.png`).

## Markdown mode

### Flags

| Flag | Type | Default | Effect |
|------|------|---------|--------|
| `--markdown` | bool | — | Reads markdown from stdin. Mutually exclusive with `--a2ui` and `--url`. |
| `--comments` | bool | false | Enables paragraph-level comment UI (inline comments + document-level comment field). |
| `--edits` | bool | false | Enables source editor tab (Preview/Source tabs). |
| `--allow-html` | bool | false | Passes raw HTML embedded in markdown through; default strips unsafe content. |

### Interaction model

When both toggles are off (comments=false, edits=false):
- Shows rendered markdown in a read-only preview.
- Single button: **OK** (or **Cancel** to exit).
- User can only acknowledge and proceed.

When `--comments` is on:
- Rendered preview is clickable. Click any block (paragraph, heading, list item, code block) to attach a comment.
- Right sidebar shows comment composer and existing comments.
- Document-level comment field at the bottom (for overall feedback not anchored to a specific block).
- Each inline comment captures: `source_line_start`, `source_line_end`, `quoted_text`, `body`.

When `--edits` is on:
- Two tabs: **Preview** (rendered) and **Source** (plain textarea with markdown source).
- Tab switcher controlled by `Cmd+/` keyboard shortcut.
- Switching tabs re-renders the preview from current source.
- Tab-indent support in the source editor (Tab key inserts spaces).
- Tracks `modified` flag: `true` if source differs from input, `false` otherwise.

When both are on:
- Preview tab includes comment pins and composer.
- Source tab is plain editor.
- Submit returns both `comments` and `edited_text`.

### Output shape

Markdown mode returns the same top-level envelope as `--a2ui` mode:

```json
{"status": "completed", "data": {...}}
{"status": "cancelled"}
{"status": "timeout"}
{"status": "error", "message": "..."}
```

The `data` shape depends on which toggles were active:

| Toggles | Output shape |
|---------|--------------|
| both off | `{"action": "acknowledge"}` |
| `--comments` only | `{"action": "submit", "data": {"comments": [...], "doc_comment": "..."}}` |
| `--edits` only | `{"action": "submit", "data": {"edited_text": "...", "modified": bool}}` |
| both on | `{"action": "submit", "data": {"comments": [...], "doc_comment": "...", "edited_text": "...", "modified": bool}}` |

**Field definitions:**

- `comments`: array of comment objects. Each has `source_line_start` (int), `source_line_end` (int), `quoted_text` (string), `body` (string). Present only if `--comments` was on. Empty array `[]` if no comments were added.
- `doc_comment`: document-level comment (string). Present only if `--comments` was on. Empty string `""` if the textarea was left blank.
- `edited_text`: full markdown source at submit time (string). Present only if `--edits` was on.
- `modified`: boolean indicating whether the source differs from the input. Present only if `--edits` was on.

### Example outputs

**Comment-only review:**

```json
{
  "status": "completed",
  "data": {
    "action": "submit",
    "data": {
      "comments": [
        {
          "source_line_start": 5,
          "source_line_end": 5,
          "quoted_text": "Phase 1: canary deploy.",
          "body": "Clarify the ramp rate."
        }
      ],
      "doc_comment": "Looks good overall."
    }
  }
}
```

**Edit-only review:**

```json
{
  "status": "completed",
  "data": {
    "action": "submit",
    "data": {
      "edited_text": "# Updated spec\n\n...",
      "modified": true
    }
  }
}
```

**Both comments and edits:**

```json
{
  "status": "completed",
  "data": {
    "action": "submit",
    "data": {
      "comments": [...],
      "doc_comment": "...",
      "edited_text": "...",
      "modified": true
    }
  }
}
```

### Keyboard shortcuts

- `Cmd+Enter` → Submit (from anywhere in the window)
- `Cmd+Enter` → Commit comment (inside the comment composer, does not submit the whole window)
- `Esc` → Cancel
- `Cmd+W` → Cancel
- `Cmd+/` → Toggle Preview/Source (when `--edits` is on)

### HTML sanitization

By default, raw HTML embedded in the markdown is stripped of unsafe constructs:
- `<script>`, `<iframe>`, `<object>`, `<embed>` elements removed entirely
- Event handler attributes (`onclick`, `onerror`, etc.) removed
- `javascript:` and `data:` URLs converted to safe placeholders
- Image data URIs allowed (allow-listed)

Use `--allow-html` to disable sanitization and pass raw HTML through. This is useful for trusted content (e.g. HTML generated by the agent itself). When `--allow-html` is on and the user edits the source (if `--edits` is on), the edited source is rendered through the same sanitization path, so injected scripts would render.

For full details and design rationale, see [`docs/specs/2026-04-17-markdown-editor-design.md`](specs/2026-04-17-markdown-editor-design.md).

## Stdout contract

A single JSON object on stdout, then the process exits. The object shape is:

```json
{"status":"completed","data":<user-submitted data>}
{"status":"shown"}
{"status":"cancelled"}
{"status":"timeout"}
{"status":"error","message":"<description>"}
```

- `completed` — web content called `window.webkit.messageHandlers.complete.postMessage(...)` or user clicked a submit button. `data` is the postMessage payload (any JSON-serializable value).
- `shown` — a `--display` tab finished its first page load. No `data`; exit 0.
- `cancelled` — user closed the window (Cmd+W, red button) or pressed Escape. No `data`.
- `timeout` — elapsed `--timeout` seconds without a result. No `data`.
- `error` — load failure, invalid URL, or other unrecoverable error. `message` is a short diagnostic.

### A2UI button responses

In `--a2ui` mode, when the user clicks a `Button`, the payload shape is:

```json
{
  "action": "<button's action.name>",
  "data": { "<fieldName>": "<value>", ... },
  "context": { /* button's action.context object, if any */ }
}
```

`data` is collected from every component with a `fieldName` property. Buttons without an `action.name` default to `"click"`.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Completed successfully (data in stdout JSON), or display tab shown (`{"status":"shown"}`). |
| 1 | Cancelled. Stdout JSON has `"status":"cancelled"`. |
| 2 | Timeout. Stdout JSON has `"status":"timeout"`. |
| 3 | Error. Stdout JSON has `"status":"error"`, stderr has more detail. |

Exit code is authoritative. Parse stdout only if you need the returned data.

## Stderr

Stderr is for diagnostics only. Never parsed by the caller. Messages include:

- `[ready]` — page fired `ready` message handler
- `[js-error] <msg> at <url>:<line>` — unhandled JavaScript error in page
- `[stdin] Invalid command: <line>` — malformed stdin command
- `[a2ui] JS eval error: <detail>` — renderer script failed to run
- `[agent] Failed to decode base64 for <path>` — bad resource in `load` command

## Web → Native bridge

Web content running in the webview can send data back to the parent via:

```js
// Signal completion (causes webview-cli to emit stdout and exit)
window.webkit.messageHandlers.complete.postMessage({any: "json"});

// Signal that the page has loaded and is ready (optional — useful for A2UI renderer)
window.webkit.messageHandlers.ready.postMessage({});
```

Any JSON-serializable object can be passed.

## Process lifecycle invariants

- The process always emits exactly one stdout JSON before exit.
- If the process receives SIGTERM/SIGINT before emitting, `applicationWillTerminate` writes `{"status":"cancelled"}` and exits.
- `NSApp.terminate` is intentionally not used — exit code is preserved via direct `exit(N)`.
- No subprocess leaks: WKWebView's GPU/network processes terminate when the parent exits.

## Shared window socket protocol (`--tab`)

Tab clients use Unix sockets. Non-live clients send one UTF-8 JSON object
followed by a newline:

```json
{"type":"open","url":"file:///tmp/review.html#summary","title":"Review","session":"payments","timeout":120,"key":"payments\u0000file:///tmp/review.html","width":1180,"height":860}
```

`key` is the session, a NUL separator, and the URL with only its fragment removed.
The hub validates it rather than trusting an arbitrary client key. `timeout` is
seconds (0 means none). Optional `width` and `height` set the first window's size;
later opens ignore them. Frames are capped at 4 MiB. An incomplete initial frame
has a five-second read deadline.

Optional open fields:

- `slot` (string): key becomes session + NUL + `slot:` + slot. Reopening replaces
  URL and title, retaining id and cancelling any prior waiter. Position stays unchanged
  before the first arrange or without an inbox; a waiting reopen otherwise joins
  the inbox top unless the human dragged it. A user-moved reopen stays where the
  human put it, with no inbox move. The flag clears after placement, so the next
  arrange may move it.
- `display` (boolean, default false): reply with `shown` after the first page load;
  the tab has no waiting client. Load failure still returns `error`.
- `live` (boolean, default false): requires `slot`; keeps the connection open for
  events and updates until a final result. Cannot be combined with `display`.
- `group` (string): stored for a new tab and returned in `list`; ignored on reopen.
  Before the first arrangement, it does not change sidebar order. After arrange,
  a new tab joins that group if it exists; waiting tabs take inbox precedence.

`--display` does not require `--slot`; `--group` does not require `--display`.
All four CLI flags require `--tab`; violations emit error JSON and exit 3 with
`--slot requires --tab`, `--display requires --tab`, `--live requires --tab`, or `--group requires --tab`.
`--live` also requires `--slot` (`--live requires --slot`) and rejects `--display`
(`--live cannot use --display`); these errors exit 3.
Empty `--slot` or `--group` values emit error JSON, print usage on stderr, and exit 3
before connecting to the hub. A raw open with an empty `slot` receives
`{"type":"result","status":"error","message":"Invalid open request"}`;
an empty `group` is treated as absent.

For non-live opens, the hub replies once, then closes the connection:

```json
{"type":"result","status":"completed","data":{"choice":"approve"}}
{"type":"result","status":"shown"}
{"type":"result","status":"cancelled"}
{"type":"result","status":"timeout"}
{"type":"result","status":"error","message":"Failed to load: …"}
```

The client removes `type`, prints exactly one existing stdout envelope and exits
0 (completed or shown) / 1 / 2 / 3. Missing or malformed replies produce error JSON and exit 3.
Data can be any JSON value, including null. A page `complete()` whose body is not valid JSON ends the client with `{"type":"result","status":"error","message":"page result is not valid JSON"}` on the socket (the CLI removes `type` and exits 3). Hub diagnostics never reach client stdout.

The socket is `$TMPDIR/wvcli-<uid>/hub.sock`, falling back to `/tmp/wvcli-<uid>/hub.sock`
when the path would exceed `sun_path`. The directory must belong to the current
uid, have mode 0700, and be a directory rather than a symlink. A `hub.lock` advisory
lock serializes daemon ownership and stale-socket cleanup. ENOENT or ECONNREFUSED
triggers detached startup and connection retries every 100 ms for up to five seconds.
The hub uses `posix_spawn` with SETSID, `/dev/null` stdin and stdout/stderr appended
to `hub.log`. Concurrent startup losers exit quietly. Socket descriptors close
on exec, and socket writes suppress SIGPIPE.
At startup in every client mode, closed standard descriptors (0, 1, 2) are opened
onto `/dev/null` read/write before any socket is created.

An open for an existing key cancels the previous waiting client, reloads the URL,
resets the timeout, and attaches the new client. Completed and timed-out tabs stay
open. Replacing an existing tab that is display-only after the open plays no sound
and requests no Dock attention; unseen/unread handling is unchanged. New tabs and
non-display reopens keep their usual notifications.
Client EOF makes a waiting tab detached, cancels its timer and injects a
warning banner; later submissions are ignored and logged. Display opener EOF never
marks the tab detached or injects that banner, including before load finishes.
Display `complete()` calls are dropped and logged as
`[ignored] <key> complete on display tab`. Completion shows
"Sent to <session>". Each tab sends at most one final result per attachment.

`complete`, `ready`, `event`, and `openExternal` are scoped to the tab. JavaScript errors
log `[js-error] <tab-key> <message> at <url>:<line>`; ready logs `[ready] <tab-key>`.
Only the explicit document load and same-document fragment changes navigate in
the webview. Other http(s) link clicks open externally. Other navigation is blocked.

Tab close cancels its waiting client. Last-tab close, window close, ⌘Q, SIGTERM,
SIGINT or SIGHUP cancel remaining clients, finish bounded socket writes, unlink the
socket and exit. Escape is ignored. The lock and log files remain for reuse.

### Live tabs

```bash
webview-cli --tab --url file:///tmp/chat/index.html --session demo --slot chat --live
webview-cli hub update <id> < update.json
```

A live open includes `"live":true` and a string `slot`. Without a slot the hub
returns `{"type":"result","status":"error","message":"live requires slot"}`;
this uses the existing open-error envelope. A live/display combination returns
that same envelope with message `live cannot use display`.

The open socket carries newline-delimited frames in both directions. The page
posts any JSON value to `window.webkit.messageHandlers.event.postMessage(data)`;
the hub sends `{"type":"event","data":…}` without ending the tab. Payloads whose
serialized UTF-8 JSON exceeds 1 MiB are dropped and logged; exactly 1 MiB is
allowed. Invalid JSON event bodies (including Date and non-finite numbers) are dropped
and logged. Events from non-live tabs are ignored. Events after opener disconnect
are dropped with `[ignored] <key> event on detached live tab`.

The live CLI immediately writes and flushes each event as `{"event":<data>}` on
stdout, then prints the usual result envelope and exits with its usual code when
the final result arrives. It forwards each JSON line from non-terminal stdin
(pipe, socket or regular file) as
`{"type":"update","data":…}` on the open socket. Objects, arrays, scalars and
null are supported. Invalid stdin JSON is logged and skipped. Closing stdin does
not close the socket or end the tab. When stdin is a terminal, it is not read;
stderr reports that updates come through `hub update`.

The transport limit is 4 MiB per frame. An oversized frame on a live connection
ends its read loop and detaches the tab; it is not skipped like an invalid update.

An attached opener may send `{"type":"update","data":…}` on its live connection.
Malformed JSON, wrong frame types and updates missing `data` are logged and
ignored without ending the tab. These frames receive no acknowledgement.
Updates dispatch `new CustomEvent('webview-cli:update',{detail:data})` in the page;
JSON serialization and parsing preserve arbitrary keys and prevent script injection.
Updates arriving during load are held until the document finishes loading.
No page reload or DOM mutation is performed by update delivery.

A controller can send `{"type":"update","id":"<tab id>","data":…}` on a separate
connection. The hub replies `{"type":"ok"}` when it accepts delivery to an attached
live tab, `{"type":"error","message":"unknown id"}` for an unknown id, or
`{"type":"error","message":"not a live tab"}` for non-live, detached or finished
tabs. Missing `data` on an attached live tab returns `Invalid update request`.
An acknowledgement means delivery was scheduled, not that page code processed it.

`Kit.live.send(data)` wraps the event handler and is a no-op outside webview-cli.
`Kit.live.on(fn)` calls `fn(detail)` for each update and returns an unsubscribe
function. These methods never call `complete`. Pages must reserve `complete()`
for a human action: an update must not submit an answer on the human's behalf.

A human `complete()` sends the final result and closes the socket. Human tab close,
forced controller close and slot reuse cancel the attachment. Opener disconnect
marks the tab detached, cancels its timer and drops later page events. Unforced
close of a waiting live tab is refused. Timeouts, load errors and hub shutdown
retain the usual final-result behavior. Non-live opens retain one-request,
one-result behavior and their existing stdout envelope.

### Control requests: version, list, arrange, close and update

A control connection sends one newline-terminated JSON object, receives one reply,
then closes. Unknown fields are ignored. Unknown or invalid `type` values, a
missing `type` without valid legacy open fields, and invalid open frames receive
`{"type":"result","status":"error","message":"Invalid open request"}`.
Valid legacy open frames without `type` are still accepted.

```json
{"type":"version"}
{"type":"version","version":"0.6.0","features":["slot","display","group","live","list","arrange","close","update","persist","restart"]}
```

A client using any of `--slot`, `--display`, `--live`, or `--group` first sends the version
request on a separate connection, then opens a second connection for `open`.
A non-version reply (including the 0.5.4 invalid-open error), malformed reply, EOF,
or five-second read timeout emits error JSON, exits 3, and never sends `open`:
`the shared window is running an older webview-cli; close the window once and retry`.
A newly started hub supports the same handshake. Clients without these flags
send the legacy open frame directly, preserving compatibility with older hubs.

This is the 0.6.0 version handshake; the feature list is fixed by that protocol.
The control implementation handles `version`, `list`, `arrange`, `close` and `update`.
Older hubs return the invalid-open error to a version request and must be
restarted after upgrading.

```json
{"type":"list"}
{"type":"tabs","selected":"0123456789abcdef","tabs":[{"id":"0123456789abcdef","session":"review","slot":null,"url":"file:///tmp/review.html#summary","title":"Review","group":null,"pinned":false,"state":"waiting","seen":false,"display":false,"movedByUser":false,"openedAt":"2026-12-10T12:05:00Z","updatedAt":"2026-12-10T12:05:00Z"}]}
```

Tab ids are the first 16 lowercase hex characters of SHA-256 over the validated
hub key (UTF-8 session, NUL, then URL without fragment or `slot:` + slot).
Tabs are returned in sidebar order; `selected` is the selected id, or null when
no tab is selected. An empty hub replies `{"type":"tabs","selected":null,"tabs":[]}`.
`slot` and `group` are strings when set, otherwise null. `display` records the
open mode; `pinned` records membership in the arrangement's pin list, and
`movedByUser` records a sidebar drag since the most recent open.

`state` uses `waiting`, `completed`, `timeout`, `detached`, `shown`, or `error`.
`shown` means a display-only tab finished its first page load. `openedAt` records tab creation;
`updatedAt` records the latest open, title, state, or seen change. Both timestamps
are ISO-8601 UTC strings. Reopening retains the id and `openedAt`; inbox placement
can change its position.

`seen` records whether, since its last open, the tab has been selected while the
window was key and visible, with neither the app hidden nor the window minimized.
Selection alone does not mark a background tab seen. Window focus and restoration
also check the selected tab. Reopening resets `seen` to false before checking
whether it is currently visible to the user. The waiting tab's dot shows while
`seen` is false.

### Arrange and sidebar interaction

Send an arrangement on its own control connection:

```json
{"type":"arrange","pinned":["c"],"inbox":"Needs you","groups":[{"label":"Needs you","ids":["b"]},{"label":"Later","ids":["a"]}],"notes":{"b":"why"}}
```

Use actual tab ids from list in place of a, b and c. Each arrange replaces the
previous arrangement. Omitted pinned/groups/notes default to empty; omitted inbox
disables inbox placement. Malformed pinned/groups receive
`{"type":"error","message":"Invalid arrange request"}` without changing the layout.

Pinned tabs come first in the given order, followed by groups in the given order.
Each nonempty group has a non-selectable header; a group containing only tabs
dragged into it still has a header. Remaining tabs retain their relative order
after the named groups, without a header. Duplicate ids appear only once (pins
take precedence over groups, then the first group wins). Notes replace the session
line in sidebar cells, and the next arrange clears notes it omits.

The reply is `{"type":"ok"}`. Unknown ids in pinned, groups or notes do not prevent
applying known ids; the reply is
`{"type":"error","message":"unknown ids: <comma-separated>"}`. Unknown ids are
deduplicated in encounter order: pinned, group ids, then sorted note keys.

After arrange, a new waiting tab or a reopen attaching a waiting client goes to
the inbox group's top. The hub stores this membership so subsequent layout passes
retain it. An empty inbox materializes at its declared group position on arrival.
If the inbox label has no declared group, the hub adds it after the declared groups.
Before the first arrange, new tabs append and reopens stay in place. Without an
inbox, new tabs append unless they request an existing group, and reopens stay put.
Display tabs do not receive inbox placement. A reopen of a user-moved tab stays
where the human put it, with no inbox move. Its movedByUser flag is cleared after
placement, so the next arrange may move it.

Drag a tab to reorder it. Local drags use pasteboard type `public.text` carrying
the tab id. Headers cannot be dragged or selected. A drop assigns the group of the
header above the drop row, or null before any header, and sets `movedByUser:true`.
Before the first arrange, a drop only reorders tabs and does not create an
arrangement or pin membership. After an arrange, a drop above the first header
keeps or sets pin membership (pinned:true); a drop into a named section removes
pin membership. After every layout or placement (drop, arrange, open/reopen, or
close), stored pins and group members follow their section's visible row order;
any members hidden by other membership claims are appended. Unclaimed trailing
rows do not become members. Clearing the moved flag on reopen therefore preserves
the visible member order, including after an arrange. The position is anchored to
that section and the tab's offset among its tabs, clamped to the section's current
tab count. A section with any tabs, including moved tabs, shows its header.
Later arrangements and inbox arrivals preserve these anchors. A user-moved reopen
stays where the human put it, with no inbox move; movedByUser clears after
placement, so the next arrange may move it. Command-1 through Command-9 and Ctrl-Tab (Shift to reverse)
select tabs in sidebar order, skipping headers.

Desktop validation: `make hub-control-smoke` starts an isolated hub and cleans up
only its own child process. It is intentionally excluded from `make test`.

### Close

```json
{"type":"close","ids":["0123456789abcdef","missing"],"force":false}
{"type":"closed","closed":[],"refused":["0123456789abcdef"],"unknown":["missing"]}
```

Each id is processed in request order. Tabs in state `waiting` are refused unless
`force` is true (default false); all other states can be closed. Forced closure
uses the same path as the sidebar x: a waiting client receives
`{"type":"result","status":"cancelled"}` and exits 1. Closing removes arrangement
membership and notes, recaptures moved-tab anchors, and lays out remaining tabs.
Each response array preserves request order. Repeated ids are processed in sequence:
a duplicate of an already closed id is unknown; repeated waiting ids are refused
unless forced. An empty ids array succeeds without shutting down an empty hub.
Missing ids or ids other than an array of strings receive
`{"type":"error","message":"Invalid close request"}` without closing anything.
Closing the last tab replies `closed` before the hub shuts down and unlinks its socket.

### Controller CLI

```bash
webview-cli hub version
webview-cli hub list
webview-cli hub arrange < arrangement.json
webview-cli hub close <id>... [--force]
webview-cli hub update <id> < update.json
webview-cli hub restart
```

These subcommands are parsed before other modes. Each sends one frame over one
connection, with no version preflight. Version/list send only `type`. Close sends
`type`, `ids`, and a boolean `force`. Arrange reads one JSON object from stdin,
replaces its `type` with `arrange`, and sends it. Update accepts any one JSON value
from stdin and sends `{"type":"update","id":"<id>","data":<stdin JSON>}`.
Update replies with `ok` for an attached live tab or `error` for an unknown or non-live id (see Live tabs).

Hub commands **never start a hub**, acquire the startup lock, or remove stale
sockets. They resolve the same secure directory and long-path fallback as tab
clients. With no socket or a refused connection, `hub list` prints
`{"type":"tabs","selected":null,"tabs":[]}` and exits 0. Every other command prints
`{"status":"error","message":"no shared window is open"}` and exits 1.

A valid reply object with a nonempty string `type` is printed verbatim as one JSON
line, including the `type` field. Exit 0 for replies other than `type:error`, and
exit 1 for `type:error` (including partially applied arrangements). Invalid JSON,
a non-object, missing/invalid type, EOF, an incomplete frame or a five-second
socket timeout produces error JSON and exit 3. The 0.5.4
`{"type":"result","status":"error","message":"Invalid open request"}` reply instead
produces error JSON and exits 3 with
`the shared window is running an older webview-cli; close the window once and retry`.
Unknown subcommands, bad arguments, or invalid stdin JSON print error JSON,
exit 3, and print a usage line on stderr. These controller exit codes are separate
from the tab-client result exit codes above.

### Restart and saved tabs

`hub restart` sends `{"type":"restart"}`; the hub replies `{"type":"restarting"}`,
writes its tabs to `tabs.json` (mode 0600, atomic rename) and exits without sending
a result to any client. SIGTERM, SIGINT and SIGHUP do the same. The command then waits
for the startup lock, starts a hub from its own binary, and prints
`{"type":"restarted","version":"<version>"}` once the socket accepts connections.
It is the one hub command that starts a hub, and only when a window is open or
`tabs.json` exists. A hub that does not know `restart` makes it exit 3.

On start a hub restores `tabs.json` before accepting connections. Waiting tabs show
"⌁ reconnecting"; display tabs come back shown; live and detached tabs come back
detached. The hub saves `tabs.json` on every sidebar refresh and deletes it when the
window closes or its last tab is closed.

A tab client whose connection ends with no result reconnects (connect only, never
spawning a hub) every 200 ms for up to `WEBVIEW_CLI_RECONNECT_SECONDS` (default 60),
at most five times per run, and re-sends its open request with `"reattach": true`.
For a restored tab with the same key, the hub binds the client without reloading,
moving or announcing the tab. A reattach for an unknown key is a normal open. An
answer clicked while no client is attached is held on the tab and delivered on
reattach, or to the next open of that key; after 90 seconds without a client the tab
is marked detached. Live clients do not reconnect.
