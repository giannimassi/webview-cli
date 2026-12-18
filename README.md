<h1 align="center">webview-cli</h1>
<p align="center">
  <strong>Native macOS UIs for CLI AI agents.</strong><br>
  <sub>~530KB · ~180ms cold start · no Electron · no npm · no runtime</sub>
</p>

<p align="center">
  <img src="media/hero-deploy.png" alt="Deploy approval window — an agent asks for production deploy approval with a native macOS UI" width="560">
</p>

<p align="center">
  <a href="https://github.com/giannimassi/webview-cli/actions"><img src="https://github.com/giannimassi/webview-cli/workflows/CI/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License"></a>
  <img src="https://img.shields.io/badge/macOS-12%2B%20·%20Apple%20Silicon-black" alt="macOS 12+, Apple Silicon">
  <img src="https://img.shields.io/badge/binary-~530KB-green" alt="~530KB">
  <img src="https://img.shields.io/badge/cold%20start-~180ms-orange" alt="~180ms">
</p>

```bash
curl -sSL https://raw.githubusercontent.com/giannimassi/webview-cli/main/install.sh | bash
```

*One command. Installs the binary via Homebrew, installs the two Claude Code skills (`webview`, `explainer`) if `~/.claude` exists, runs a smoke test.*

---

## ~530KB vs Electron's 50MB+

Your AI agent needs to ask you a question that doesn't fit in a terminal prompt. The choices today:

- **Electron app:** 50MB+ runtime, 500–800ms cold start, requires a persistent app bundle. Way too heavy for a subprocess the agent spawns 20 times per session.
- **Tauri / Wails:** 8–15MB, 300–500ms. Still too heavy, still designed as app frameworks.
- **`osascript` AppleScript dialog:** built-in, ~300ms, gives you 2 buttons and a text field. Useless for anything structured.
- **Terminal `[y/N]`:** the default. Fine for yes/no, terrible for "review this diff" or "pick one of these 12 PRs."

**webview-cli:** ~530KB single binary, ~180ms cold start, a real native macOS window, structured JSON back to the agent, process dies clean.

| | webview-cli | Electron | Tauri / Wails | osascript |
|---|---|---|---|---|
| Binary size | **~530KB** | 50MB+ | 8–15MB | built-in |
| Cold start | **~180ms** | 500–800ms | 300–500ms | ~300ms |
| Rich HTML/CSS UI | ✅ | ✅ | ✅ | ❌ |
| Structured JSON out | ✅ | app-specific | app-specific | ❌ (string) |
| Spawnable subprocess | ✅ | ❌ (app lifecycle) | ❌ (app lifecycle) | ✅ |
| Runtime deps | **none** | Electron bundle | WebView2/WebKit2 + Rust | none |
| Agent-first design | ✅ | ❌ | ❌ | ❌ |

## Why it's this small

The numbers aren't optimization magic. They come from not bundling things that were already there.

**WKWebView is already on your Mac.** The same engine Safari uses. We wrap it instead of shipping Chromium. That's ~50MB saved, no install-time download, and a decade of Apple's work on rendering correctness and memory management comes for free.

**The Swift runtime ships with macOS 12+.** `libswiftCore`, `libswiftFoundation`, and friends live on the OS. We don't bundle them, version-pin them, or worry about ABI skew. Another ~12MB avoided, and none of the dylib-shipping pain that usually comes with cross-platform Swift.

**A2UI is declarative, not imperative.** Your agent describes *what* UI it wants in a flat JSONL stream; the renderer decides how to lay it out, handle focus, and collect form data. a few hundred lines of vanilla JavaScript covers the entire catalog — no React, no templating engine, no build step.

Each subtraction compounded. Together they produced a binary that starts in ~180ms — faster than Electron finishes parsing its own bootstrap scripts.

## Who it's for

Agent developers on macOS.

Claude Code was macOS-first. Cursor is macOS-first. Codex CLI, ChatGPT Desktop, Raycast, Warp, the wave of indie MCP servers being published on GitHub every week — the people building and using agent workflows skew heavily toward macOS. If you've opened Claude Code recently, you're probably holding a Mac.

macOS-only is a choice, not a gap. A Linux port (GTK + WebKit2) and a Windows port (WebView2) are both technically straightforward, and the protocol is platform-independent — but shipping them at v0.1 would mean three build pipelines, three sets of edge cases, and slower iteration on the platform the audience actually uses. **Depth over breadth.** If you need this on another OS badly enough to maintain a port, open an issue — a clean implementation gets merged.

---

## Use it

### With Claude Code

Install the bundled skill once:

```bash
ln -s "$(pwd)/skill" ~/.claude/skills/webview   # or use the installer flag
```

Then ask your agent anything that needs structured input from you. The skill handles the rest — generates A2UI, spawns the binary, parses the result, returns typed data. You never write JSONL by hand.

**Example: deploy approval.** Agent says:

> "I'm about to deploy `payment-service` to production. Should I proceed?"

The skill opens a native window with the change summary, a rollout radio (canary / full), a comment field, and Approve/Cancel. You click. The agent receives:

```json
{"action": "approve", "data": {"rollout": "canary", "note": "Monitoring on standby"}}
```

and continues. No terminal input. No context loss.

Other patterns the skill handles out of the box: single-select from agent-found options (PRs to review, branches to rebase), multi-field config forms, diff-and-acknowledge flows. Full skill docs: [`skill/SKILL.md`](skill/SKILL.md).

### Explainer pages

A second bundled skill, [`skills/explainer`](skills/explainer/SKILL.md), makes the agent answer "explain X", "how does Y work", an investigation result or a decision with a **one-page visual explainer** instead of a wall of terminal text: the verdict first, one diagram or chart that carries the point, the evidence one click away. Pages open by `file://`, as a tab in the [shared window](#shared-window---tab), and can send the reader's answer back to the agent:

- **`Kit.review`**: one card per decision, a preselected recommendation, evidence and notes, an optional general comment, Apply / Cancel → `{action, decisions, notes, comment}`.
- **`Kit.feedback`**: sign-off on a plan, draft or report. Approve / Request changes with a comment, optionally a comment box under every section → `{action, comment, comments}`.
- **`Kit.reply`**: a reply box for read-only pages, so the reader can answer the session that opened the page → `{action:"reply", comment}`.

<p align="center">
  <img src="media/explainer-review.png" alt="Explainer page: a storage-migration decision with a verdict pill, KPIs, a flow diagram and Kit.review cards with a running total" width="720">
</p>

It ships a dependency-free component kit (`Kit.flow`, `Kit.line`, `Kit.waterfall`, `Kit.status`, `Kit.review`, `Kit.feedback`, `Kit.beforeAfter`, …), a page skeleton, per-use-case layouts, and scripts to create, open and screenshot a page. Every component is rendered with sample data in [`assets/gallery.html`](skills/explainer/assets/gallery.html); the page above is [`examples/explainer-review.html`](examples/explainer-review.html).

<p align="center">
  <img src="media/explainer-gallery.png" alt="Explainer component gallery: KPIs, a flow diagram, bars and an annotated line chart" width="720">
</p>

```bash
ln -s "$(pwd)/skills/explainer" ~/.claude/skills/explainer   # or use the installer
```

### With OpenAI Codex CLI, Gemini CLI, or any subprocess-capable agent

The binary is protocol-agnostic. Anything that can `spawn_subprocess` and read stdout works:

```python
import subprocess, json

result = subprocess.run(
    ["webview-cli", "--a2ui", "--timeout", "120"],
    input=your_a2ui_jsonl,
    capture_output=True, text=True
)
# result.returncode: 0=submitted, 1=cancelled, 2=timeout, 3=error
# json.loads(result.stdout) has {"status", "data": {"action", "data": {...}}}
```

A complete wrapper plus a Codex tool definition you can paste into your agent config: [`examples/openai-codex-tool.md`](examples/openai-codex-tool.md).

### From a shell script or MCP server

It's a Unix tool. Stdin in, stdout out, exit codes report outcome. Pipes work. Blocking works. Put it wherever a subprocess can run:

```bash
# Approval gate in a CI/deploy script
RESULT=$(cat my-form.jsonl | webview-cli --a2ui --title "Deploy?" --timeout 300)
case $? in
  0) ACTION=$(echo "$RESULT" | jq -r '.data.action'); [ "$ACTION" = "approve" ] && deploy ;;
  1) echo "User cancelled." ;;
  2) echo "Timed out — no response in 5 min." ;;
esac
```

### Your own HTML page (`--url`)

When A2UI isn't enough, write the page yourself and open it by `file://` (or `http(s)://`). The page answers by posting any JSON object, which webview-cli prints on stdout before exiting:

```bash
webview-cli --url "file://$PWD/examples/form.html" --title "Approve?" --timeout 300
```

```js
window.webkit.messageHandlers.complete.postMessage({action: "approve", note: "ship it"});
```

The bridge (`complete`, `ready`) and the stdout contract are in [`docs/protocol.md`](docs/protocol.md).

---

## Common patterns

<table>
<tr>
<td width="50%" valign="top">

### Pick from options

Agent enumerates candidates (PRs, branches, files). User picks one with radio buttons. Agent proceeds with the choice.

<img src="media/select-pr.png" alt="PR picker with 5 options" width="100%">

</td>
<td width="50%" valign="top">

### Multi-field config

Text inputs + selects + checkboxes in one native form. Better than six `read -p` prompts in a row.

<img src="media/form-config.png" alt="Multi-field config form" width="100%">

</td>
</tr>
<tr>
<td width="50%" valign="top">

### Destructive confirmation

Irreversible action with context, safety checkbox, and a danger-variant button. Prevents the "yes 40 times in a row" mistake.

<img src="media/confirm-destructive.png" alt="Destructive confirmation with safety check" width="100%">

</td>
<td width="50%" valign="top">

### Triage / classification

Priority dropdown, complexity radio, and notes in one native form. Agent gets structured metadata back to act on.

<img src="media/triage.png" alt="Triage form" width="100%">

</td>
</tr>
<tr>
<td width="50%" valign="top">

### Markdown review

Agent generates a spec or doc. User reviews with paragraph-level comments, optionally edits the source, and submits structured feedback. Agent reads the review and can iterate.

```bash
webview-cli --markdown --comments --edits < spec.md
```

[Full example](examples/markdown-review.md)

</td>
<td width="50%" valign="top">

### Combine markdown review with form

Review a spec AND pick options in one window. Comments, edits, and form fields together.

[Full example](examples/markdown-review-edits.md)

</td>
</tr>

</table>

## Headless snapshot (`--snapshot`)

```bash
webview-cli --url "file://$PWD/page.html" --width 1100 --height 860 --timeout 7 --snapshot shot.png
```

Renders the page offscreen in the same WebKit engine, with no window on screen, no Dock
icon and no change of focus. It writes the viewport (2x on Retina) once the page posts to
`window.webkit.messageHandlers.ready`, then exits 0; `[ready]` and `[js-error]` lines go to
stderr as usual. At `--timeout` without a ready signal it writes the PNG anyway and exits 2.
Add a `#anchor` to the URL to shoot one section. Works with `--url` only.

## Shared window (`--tab`)

```bash
webview-cli --tab --url file:///tmp/review.html --session payments --title "Payment review"
webview-cli --tab --url https://example.com/report --session analytics --timeout 300
```

<p align="center">
  <img src="media/shared-window.png" alt="Shared window: a sidebar with three tabs labelled by session, one marked unread, and an explainer page with an Approve / Request changes bar" width="720">
</p>

Each invocation waits for its own result while its page lives in a tab in one shared
window. The sidebar shows the session (default: current directory basename), page
title and sent, timed out or detached state. Reopening the same session and URL
(ignoring `#fragment`) reloads that tab and cancels its previous waiting client.
Submitting or timing out leaves the page readable; a disconnected client's tab
shows that choices can no longer be sent.

Click rows, use ⌘1…⌘9 or ⌃Tab / ⌃⇧Tab to switch, and ⌘W to close a tab.
Escape does nothing in this mode. Closing the window or quitting cancels all
waiting clients. The hub exits after the last tab closes. The first page brings
the window forward; later pages never take focus, and each one plays a soft
"Tink". They never switch away from the tab you are reading: a new tab shows as
unread (●), and if the window is in the background the Dock icon bounces once.

`--tab` requires explicit `--url` with `file://`, `http://` or `https://`.
The first client sets `--width` / `--height` (defaults: 1180×860); `--title` and
`--timeout` apply per tab. Without `--tab`, existing modes behave as before.
The hub starts detached automatically; logs are in `$TMPDIR/wvcli-<uid>/hub.log`
(or `/tmp/wvcli-<uid>/hub.log` for an overlong TMPDIR).

With 0.6+, `--slot <name>` reuses one tab per session across different URLs.
Reopening cancels its previous waiting client: keep all pending questions on one
page. `--display` returns `{"status":"shown"}` after load and leaves a readable
tab without a detached banner. `--group <label>` places a new tab in an existing
group (waiting tabs take inbox precedence). These flags require `--tab`.

Controllers can inspect and arrange the window:

```bash
webview-cli hub version
webview-cli hub list
webview-cli hub arrange < arrangement.json
webview-cli hub close <id>                 # refuses a waiting tab
webview-cli hub close <id> --force         # cancels its waiting client
webview-cli hub restart                    # new binary, same tabs, clients keep waiting
```

`list` returns ids, sidebar order, selected tab, state and whether each tab has been
seen while the window was visible and key. Arrangements set pins, ordered groups,
an inbox for fresh questions and sidebar notes. Human drags are respected until
that tab is reopened. Control commands never launch the hub; without one, `list`
returns an empty list and the other commands exit 1. No control command submits a
result for the user. An older running hub must be closed once after upgrading.

The window keeps its tabs across a restart. It saves them (with groups, pins, notes
and the selection) to `tabs.json` in its directory and shows them again when the next
hub starts. `hub restart` (or `kill -TERM` on the hub) leaves without answering any
client; a waiting client reconnects for up to 60 seconds
(`WEBVIEW_CLI_RECONNECT_SECONDS`) and is bound to the same tab without a reload.
An answer given while the client is away is held and sent when it comes back; a
tab whose client is gone after 90 seconds is marked detached. Closing the window
or its last tab forgets the saved tabs. After `brew upgrade`, run `hub restart`
from the new binary to move the window onto it.

Live tabs keep the page open across exchanges:

```bash
webview-cli --tab --url file:///tmp/chat/index.html --session demo --slot chat --live
webview-cli hub update <id> < update.json
```

`--live` needs a slot and cannot use `--display`. Page events (`Kit.live.send(data)`)
appear as JSON lines on stdout. Stdin JSON lines or `hub update` deliver data to
`Kit.live.on(fn)` through the `webview-cli:update` DOM event. Events and updates do
not complete the tab; only a human action in the page should call `complete()`.
See [the protocol](docs/protocol.md#shared-window-socket-protocol---tab) for frame
shapes, exit codes and lifecycle details.

For desktop validation, run `bash scripts/hub-smoke.sh ./webview-cli`.
`make test` runs without windows: it checks native input, file operations and
client/socket behavior, plus renderer behavior in jsdom. Native AppKit/WebKit
integration is covered by the desktop smoke checklist.


## Custom name and icon

Set `WEBVIEW_CLI_NAME` and `WEBVIEW_CLI_ICON` (a PNG path), or put them in `~/.config/webview-cli/name` and `~/.config/webview-cli/icon.png`. The name becomes the shared window's title and the process name; the icon replaces the Dock icon. The Dock's hover label still shows the binary name.

## Folder browser (`--folder`)

`webview-cli --folder [path]` browses a directory: markdown files render inline, other files open in their default app. Without a path it shows a folder picker.

## Editor mode (`--editor`)

```bash
webview-cli --editor ./docs          # open a directory
webview-cli --editor ./notes/spec.md # open a single file (its dir becomes the tree root)
```

Turns the same tiny binary into a native text editor — a file-tree sidebar, syntax highlighting, markdown preview with clickable links, and frontmatter shown as a metadata block. Edits save to disk in place (`⌘S`); the window stays open so you keep navigating.

<p align="center">
  <img src="media/editor.png" alt="Editor mode: a file tree on the left and a rendered markdown preview with Preview / Source tabs" width="720">
</p>

- **File tree** — lazy-expanding sidebar (dotfiles hidden, directories first). Click to open.
- **⌘P quick-open** — fuzzy-find any file by name/path and jump to it. **⌘⇧F** — search file contents across the tree; results group by file with line numbers, click to open at the match.
- **Syntax highlighting** — code files open in a live highlighted editor; fenced code blocks in markdown previews are colored too. ~12 languages + a c-like fallback, all HTML-escaped.
- **Markdown** — Preview/Source tabs. External `http(s)` links open in your browser; relative links (`./other.md`) open in the editor. A leading `---` YAML frontmatter block is surfaced as metadata, not hidden.
- **Review flow preserved** — add `--comments` to click a preview block and attach feedback; **Submit** (`⌘↵`) returns `{action:"submit", file, edited_text, comments}` on stdout and closes, just like `--markdown --comments`.

All filesystem access is scoped to the opened root — `../` and symlink escapes are rejected. The editor talks to the binary over a small `fileOp` bridge (`listDir`/`readFile`/`writeFile`), which is also driveable via stdin (`{"type":"fileop",...}`) for scripting and tests.

<details>
<summary><b>What the raw A2UI JSONL looks like</b> (click to expand — the skill writes this for you)</summary>

```json
{"surfaceUpdate":{"components":[{"id":"root","component":{"Column":{"children":{"explicitList":["card"]}}}}]}}
{"surfaceUpdate":{"components":[{"id":"card","component":{"Card":{"children":{"explicitList":["title","diff","risk","note","btns"]}}}}]}}
{"surfaceUpdate":{"components":[{"id":"title","component":{"Text":{"usageHint":"h2","text":{"literalString":"Deploy payment-service to prod?"}}}}]}}
{"surfaceUpdate":{"components":[{"id":"diff","component":{"Text":{"usageHint":"body","text":{"literalString":"3 files · +47/-12 · CI green · ENG-1234"}}}}]}}
{"surfaceUpdate":{"components":[{"id":"risk","component":{"RadioGroup":{"label":{"literalString":"Rollout"},"fieldName":"rollout","options":[{"value":"canary","label":"Canary (10%)"},{"value":"full","label":"Full rollout"}]}}}]}}
{"surfaceUpdate":{"components":[{"id":"note","component":{"TextInput":{"label":{"literalString":"Deploy note"},"fieldName":"note","multiline":true}}}]}}
{"surfaceUpdate":{"components":[{"id":"btns","component":{"Row":{"alignment":"end","children":{"explicitList":["c","go"]}}}}]}}
{"surfaceUpdate":{"components":[{"id":"c","component":{"Button":{"label":{"literalString":"Cancel"},"variant":"secondary","action":{"name":"cancel"}}}}]}}
{"surfaceUpdate":{"components":[{"id":"go","component":{"Button":{"label":{"literalString":"Deploy"},"variant":"success","action":{"name":"approve"}}}}]}}
{"beginRendering":{"root":"root"}}
```

That's the whole approval UI above. One line per component, flat adjacency list, LLM-friendly to generate. The skill produces this from a short natural-language description of the UI.

</details>

---

## Install

### One command (recommended)

```bash
curl -sSL https://raw.githubusercontent.com/giannimassi/webview-cli/main/install.sh | bash
```

Handles Homebrew tap + formula install + Claude Code skills (`~/.claude/skills/webview` and `~/.claude/skills/explainer`, never overwriting existing ones) + smoke test. Flags:

- `--with-claude-skill` — force skills install even if `~/.claude` not detected
- `--no-claude-skill` — skip skills install

### Homebrew only

```bash
brew tap giannimassi/tap
brew install webview-cli
```

### From source

```bash
git clone https://github.com/giannimassi/webview-cli.git
cd webview-cli
make install   # copies to ~/bin/webview-cli
```

Requires an Apple Silicon Mac on macOS 12+ and the Swift toolchain (Xcode Command Line Tools is enough). The build targets `arm64` only.

---

## Supported A2UI components

`Text`, `TextInput`, `Button`, `Column`, `Row`, `Card`, `Select`, `Checkbox`, `RadioGroup`, `Image`, `Divider`. Subset of [Google's A2UI v0.8 standard catalog](https://a2ui.org/specification/v0.8-a2ui/). Plus one extension, `MarkdownDoc`, which embeds the markdown review surface (comments, edits) in a form.

Full prop reference: [`docs/a2ui-subset.md`](docs/a2ui-subset.md). Protocol reference: [`docs/protocol.md`](docs/protocol.md). Architecture tour: [`docs/architecture.md`](docs/architecture.md).

---

## How it works

One Swift file (~3,700 lines, most of it the embedded renderer and editor). `NSApplication` with `.regular` policy (Dock icon + ⌘-Tab), one `NSWindow` with a `WKWebView`, `WKScriptMessageHandler` bridging JS events to stdout, `WKURLSchemeHandler` serving an embedded renderer via `agent://`. Stdin feeds A2UI JSONL into the renderer. With `--tab`, a detached hub process owns one shared window (an `NSTableView` sidebar beside one `WKWebView` per tab) and each client talks to it over a per-user Unix socket.

The renderer itself is a few hundred lines of vanilla ES — no React, no framework, no build step. It's embedded as a string literal in the Swift binary. "What CSS framework is that?" is a frequent question. The answer is none — system fonts, `-apple-system`, CSS custom properties, ~60 lines of hand-written styles.

See [`docs/architecture.md`](docs/architecture.md) for the tour.

---

## License

MIT — see [LICENSE](LICENSE).

## Credits

- [A2UI](https://a2ui.org/) by Google — the declarative UI spec this renders a subset of
- Opus 4.7 — this tool was built in one evening with Claude Code driving the keyboard. It pairs well with its builder.

---

<p align="center">
  Built by <a href="https://github.com/giannimassi">@giannimassi</a>. If this unblocks one of your agent workflows, <a href="https://github.com/giannimassi/webview-cli">a star</a> is appreciated.
</p>
