# Architecture

One Swift file (~3,700 lines, most of it the embedded renderer and editor). This doc explains the shape.

## Process shape

```
Parent (shell / Claude Code / MCP server)
   │
   │ spawn("webview-cli", [args])
   │ stdin  = A2UI JSONL or agent:// load commands
   │ stdout = final JSON result
   │ stderr = diagnostics
   ▼
webview-cli (NSApplication.regular)
   ├── NSWindow (borderless, programmatic — no XIB)
   │    └── WKWebView
   │         ├── WKURLSchemeHandler for agent://
   │         ├── WKScriptMessageHandler for complete / ready
   │         └── WKNavigationDelegate (didFinish, didFail*)
   ├── stdin reader (DispatchSourceRead on FD 0)
   ├── Timer (for --timeout)
   └── NSEvent local monitor (Escape key)
```

## Why NSApplication at all

WKWebView cannot run without a live `NSApplication` main run loop — there is no "headless WKWebView" on macOS. Minimum viable setup:

```swift
let app = NSApplication.shared
app.setActivationPolicy(.regular)    // Dock icon + ⌘-Tab
app.delegate = delegate
app.run()                            // blocks; drives the event loop
```

Every mode uses the `.regular` activation policy: the window gets a Dock icon (drawn by `makeAppIcon()`) and a ⌘-Tab entry, so a prompt that opens behind other windows can still be found. Earlier versions used `.accessory` (no Dock icon) for the agent-prompt modes, which made a hidden window impossible to bring back.

## Lifecycle

1. `main` parses CLI args into `Config`
2. `NSApplication` starts, activation policy set to `.regular`
3. `applicationDidFinishLaunching` fires → `AppCoordinator.run()`:
   - Configures `WKWebViewConfiguration` (message handlers, user script, scheme handler)
   - Creates `NSWindow` + `WKWebView`
   - If `--a2ui`: loads the built-in renderer from the scheme handler, reads stdin JSONL in a background thread, flushes to JS on `didFinish`
   - If `--url`: validates URL, loads it
   - Starts optional `--timeout` timer
4. User interacts. Web content calls `window.webkit.messageHandlers.complete.postMessage(...)`.
5. `userContentController(_:didReceive:)` catches the message → `emitAndExit(status: "completed", data: body, code: 0)`
6. `emitAndExit` serializes JSON, writes to stdout, calls `exit(0)`.

## Why `exit()` and not `NSApp.terminate(nil)`

`NSApp.terminate` always calls `exit(0)` internally, which loses our exit code semantics. Direct `exit(N)` preserves the cancel/timeout/error codes. `applicationWillTerminate` still fires via the OS's SIGTERM handler to provide a safety-net JSON emit if the process is killed externally before `emitAndExit` runs.

## The agent:// scheme

`WKURLSchemeHandler` is registered at `WKWebViewConfiguration.setURLSchemeHandler(_, forURLScheme: "agent")`. Requests to `agent://host/<path>` hit `AgentSchemeHandler.webView(_:start:)` which looks up `<path>` in an in-memory `[String: (Data, String)]` map (content + MIME type).

Resources are pushed into the map via stdin `load` commands. No HTTP server, no port allocation, no temp files. This enables:

- `--a2ui` mode: the renderer HTML/CSS/JS are preloaded before the webview navigates to `agent://host/index.html`
- Custom HTML mode: agents pipe arbitrary static sites (base64-encoded) and the webview serves them from memory

## The A2UI renderer

Embedded as a string literal in `main.swift` (`a2uiRendererHTML`, `a2uiRendererCSS`, `a2uiRendererJS`). The JS is a few hundred lines of vanilla ES — no React, no framework, no build step. It:

1. Accepts a JSONL array via `window.__a2uiLoad(jsonString)` (called from Swift via `evaluateJavaScript`)
2. Parses messages into a `Map<componentId, component>` (adjacency list model)
3. Recursively renders from the `beginRendering.root` ID → DOM
4. Wires Button clicks to `window.webkit.messageHandlers.complete.postMessage({action, data, context})`

Why embed instead of ship as separate files? The binary-is-the-release story. `brew install` drops one file. No post-install steps, no surprising paths, no version skew between binary and JS.

## stdin → JS: UTF-8 safety

Naive approach: `evaluateJavaScript("__a2uiLoad('\(payload)')")` breaks on quotes and multibyte chars. Current approach: base64-encode in Swift, decode in JS with `TextDecoder('utf-8')`.

```swift
let b64 = Data(payload.utf8).base64EncodedString()
let js = "window.__a2uiLoad(new TextDecoder('utf-8').decode(Uint8Array.from(atob('\(b64)'), c => c.charCodeAt(0))))"
```

This preserves em-dashes, emoji, CJK, and any other non-ASCII content the agent might generate.

## Race-free stdin/render handoff

A subtle bug in an earlier version: stdin could finish before the webview had loaded the renderer script, so `window.__a2uiLoad` was undefined when Swift called `evaluateJavaScript`. Fix:

1. stdin read completes → store payload in `pendingA2UIPayload`
2. `WKNavigationDelegate.webView(_:didFinish:)` fires → set `rendererReady = true`
3. `flushA2UIIfReady()` runs whenever either side completes — guarded by both flags

This handles both "stdin first" and "navigation first" orderings correctly.

## What's intentionally missing

- **No persistent state**: each invocation is isolated. Cookies, localStorage, and `WKWebsiteDataStore` are ephemeral. OAuth flows that require persisted sessions need a separate mechanism (out of scope for v0.1).
- **Single-window IPC uses stdio**. Shared-window mode adds a local Unix socket as described below.
- **No sandboxing**: v0.1 assumes trusted agents. CSP + App Sandbox entitlements planned for v1.1.

## Shared window hub

`--tab` branches before NSApplication initialization. `runHubClient` validates the
URL, obtains a private socket directory, connects (or spawns a detached `--hub`),
sends an open frame, then waits for its result (or streams events and updates for `--live`). New open flags first negotiate the 0.6.0 version on a separate connection. It never creates an AppKit object.
`runHub` binds the socket before starting AppKit, holds `hub.lock` for its lifetime,
and starts one `.regular` application with the existing Dock icon.

`HubCoordinator` owns the listener, client connections, window, native NSTableView
sidebar and ordered tabs. It lazily creates the window for the first valid open.
The main queue serializes tab mutations and UI work. Connection readers and
bounded result writers run off the main queue. A duplicated write descriptor
keeps a disconnected client's descriptor from being reused during a pending send.

The listener dispatches requests by `type`: `version` reports the protocol and features;
`list` snapshots sidebar order, selection and tab state; `arrange` replaces pins,
groups, inbox and notes; `close` refuses waiting tabs unless forced; and `update`
delivers data only to an attached live tab. Control requests never start a hub.
Legacy open frames without `type` remain accepted. Main-queue handlers apply all
model changes, preserving user-dragged positions. Slot keys retain a tab across URL
changes; display tabs return `shown` after load without a waiting attachment or
detached banner. Live attachments forward page events and receive updates as DOM
`webview-cli:update` events without reloading or completing the page.

`HubTab` owns one WKWebView, bridge, navigation delegate, timeout and title
observation. Each tab uses an ephemeral data store. Switching removes a webview
from the content area but retains the instance, preserving form and scroll state.
Disposal removes bridge handlers to break WebKit's handler retain cycle.
`HubRow` supplies two truncated labels and a hover/selection close button using
system colors. `revealTab(_:activate:)` owns selection and activation. A new window comes to the front; a tab added to an existing window never takes focus or the selection: it shows as unread (●), and if the app is in the background the Dock icon bounces once. Reopening the selected tab reloads it in place. Every added tab plays the system "Tink" sound.

Reopen cancels the old attachment and reloads the retained webview. Completion,
timeout and disconnect release the client attachment while preserving the page.
Bridge messages are disabled during document replacement until the new navigation
commits. Shutdown cancels every pending peer and allows up to two seconds for
result writes before releasing the socket and ownership lock.

`make test` explicitly sets `WVCLI_TEST_NO_WINDOW=1`. This uses `runHeadlessChecks`
for existing native input/FileService/lifecycle checks before initializing AppKit;
it does not exercise native rendering. The jsdom harnesses exercise the embedded
renderers, and `scripts/hub-tests.py` runs actual clients against fake Unix servers.
`scripts/hub-transport-tests.py` compiles the transport helpers with Foundation only
and checks framing, locks, single-result writes, SIGPIPE and detached SETSID/stdio.
`scripts/hub-smoke.sh` is a separate desktop check for native rendering, shared
window behavior, detached startup, replacement and client death. Test fixtures can
be retained with `WVCLI_TEST_KEEP_FILES=1` (enabled by make); none are repository files.

The build strips local symbols (`strip -x`) after compilation to keep the shared-window
binary within the 600KB (614400-byte) CI budget; exported symbols and runtime metadata remain.
