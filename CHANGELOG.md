# Changelog

All notable changes to webview-cli. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.6.12] — 2026-12-18

### Added

- Shared window: tabs survive a restart. The hub saves its tabs, groups, pins, notes and selection to `tabs.json` and shows them again when it starts.
- `webview-cli hub restart` moves the window onto the binary that runs it without closing tabs or cancelling waiting clients. SIGTERM, SIGINT and SIGHUP leave the same way.
- Tab clients reconnect after a restart (up to 60 s, `WEBVIEW_CLI_RECONNECT_SECONDS`) and are bound to the same tab without a reload. An answer clicked meanwhile is held and delivered when the client returns.

## [0.6.11] — 2026-12-18

### Added

- Shared window: a sidebar button in the title bar (and View > Toggle Sidebar, ⌃⌘S) folds the tab list so the selected tab fills the window, and brings it back at its previous width.

### Fixed

- Explainer tests: `open-replace-test.sh` writes its fake binary with printf instead of a heredoc, which could hang under Homebrew bash 5.3.

## [0.6.10] — 2026-12-18

### Fixed

- Shared window: a tab replaced by a newer open of the same slot or page now ends its waiting client with status `replaced` (still exit 1 for raw callers) instead of `cancelled`, so a replace can be told apart from the reader closing the tab.
- Explainer: `open.sh` exits 0 for a replaced run, so a reopen no longer shows the earlier background command as failed. Each run writes to its own temp file and moves it into `result.json` only while it is still the folder's current run, so a replaced run can no longer write `{"status":"cancelled"}` over the file the new tab answers into. With a hub older than this release, a superseded run's `cancelled` is treated as a replace too.

## [0.6.9] — 2026-12-18

### Added

- Explainer: `shot.sh` prints the page outline (each `<section id>` with its `<h2>`) and marks static sections unchanged since the reader last saw the page. SKILL.md asks the session to go through every outline line before a reopen and delete or rewrite sections about finished work, so a section left behind by splice-style edits no longer survives reopens.

## [0.6.8] — 2026-12-15

### Added

- Explainer skill: two standard cards, one for landing a PR (Merge / Merge and release / Hold, nothing preselected, PR read right before the page opens) and one to close a finished session from its Results page.

## [0.6.7] — 2026-12-15

### Fixed

- Explainer page history: an answer given on a page that open.sh had not recorded as shown (first opened by an older open.sh, or relaunched outside open.sh) is now kept as a turn, marked as having no saved page. It used to be dropped at the next reopen.

## [0.6.6] — 2026-12-15

### Fixed

- Shared window: a tab may load file pages from its own folder in an iframe, so `Kit.turns` shows an archived page instead of a blank box. Every other subframe load is still cancelled.

## [0.6.5] — 2026-12-14

### Added

- Explainer: pages keep their history. Before reopening a page, `open.sh` keeps the previous version and its answer in `turns/NNN/` and lists them in `turns/turns.js`. `Kit.turns` shows them as collapsible rows: the decision, the note verbatim, the page as it was shown (view-only) and what happened next. The starter page includes it, and SKILL.md asks for a "Since your last answer" section when a page is reopened after an answer.
- Explainer: `open.sh` ignores `EXPLAINER_GROUP` on a page that asks something (`Kit.review` or `Kit.feedback`), so a question always lands in the window's inbox.
- `Kit.review` payloads also carry `labels` (the chosen choice's label) and `titles` (each item's title).

## [0.6.4] — 2026-12-14

### Fixed

- Shared window: a waiting tab opened or reopened with `--group` goes to that group when the arrangement has it, instead of always moving to the inbox. A status page reopened with `--group "Waiting on others"` no longer jumps into "Needs you".

## [0.6.3] — 2026-12-14

### Added

- Shared window: each tab row shows when its page was last published (`14:05` today, `Dec 12 14:05` earlier), and `hub list` returns it as `publishedAt`.

### Fixed

- Shared window: a new waiting tab whose inbox group the arrangement did not declare now creates that group at the top, not below the last group (it landed under "Done").

## [0.6.2] — 2026-12-12

### Changed

- Explainer: builds take fewer turns. SKILL.md builds a page in one Bash call (`new.sh` with the page on stdin, then `shot.sh`), patches `index.html` when iterating, and replaces the Kit API table with a cheat sheet of exact data shapes that the smoke test runs against `kit.js`.
- Explainer: `new.sh <slug> [base-dir] -` reads the page from stdin. It never overwrites an existing page.
- Explainer: `shot.sh` downscales screenshots to 1x (CSS width) with `sips`, about a quarter of the image tokens to read back. With `node` on PATH it also prints inline-script syntax errors with their line in `index.html`, instead of WebKit's `Script error. at :0`.
- Explainer: `open.sh` writes `EXPLAINER_GROUP` to `<dir>/.group` before the page opens, so a tool arranging the window can tell which group a waiting page asked for.

## [0.6.1] — 2026-12-11

### Added

- Explainer: `Kit.reply` gives a read-only page a sticky reply box. Send completes the page once with `{action:"reply", comment}`; empty text is refused, and closing without sending stays `cancelled`.
- Explainer: `Kit.review` has an optional "Anything else?" box in its footer. The payload gains `comment` (trimmed text, `""` when empty) on both apply and cancel.

## [0.6.0] — 2026-12-11

### Added

- **Shared window control.** `webview-cli hub version|list|arrange|close|update` drives a running shared window without ever starting one. `list` returns every tab with its id, session, state, group and whether it has been seen. `arrange` pins tabs, sorts them into named groups with headers, adds a one-line note per tab, and sets an inbox group where new waiting tabs arrive. `close` closes tabs by id, and closing a waiting tab needs `--force`, which cancels its client.
- **Slots, display tabs and groups on open.** `--slot <name>` gives a session one stable tab that later opens replace. `--display` returns `{"status":"shown"}` once the page loads instead of waiting for a result. `--group <label>` places a new tab under a group.
- **Live tabs.** `--live` (with `--slot`) keeps a tab attached. The page sends events with `Kit.live.send`, which print as `{"event":…}` lines, and receives updates from stdin or `hub update` through `Kit.live.on`. Live exchanges never complete the page.
- Tabs can be dragged in the sidebar. A dragged tab stays where it was put across arrangements and reopens.
- Explainer: `open.sh` honours `EXPLAINER_SLOT`, `EXPLAINER_DISPLAY` and `EXPLAINER_GROUP` when the running window supports them. `Kit.review` accepts `default: null`, so Apply stays disabled until a choice is picked.

### Changed

- Built with `-Osize`. The binary is about 530 KB, and the CI size budget is now 600 KB.
- Reopening a display tab no longer plays a sound or bounces the Dock icon.

### Upgrading

- A shared window started by 0.5.x must be closed once. New clients that use slots, display tabs, groups or live tabs refuse to talk to an older window and say so.

## [0.5.4] — 2026-12-10

### Added

- `--snapshot <png>`: render `--url` offscreen and write the viewport to a PNG, with no window, Dock icon or focus change. Exits 0 after the page's ready signal, 2 at `--timeout`. The explainer's `shot.sh` uses it, falling back to a window capture on older binaries.

### Changed

- Shared window: a new tab no longer switches away from the tab being read, even when the window is active. It shows as unread; the Dock icon bounces only when the window is in the background.

## [0.5.3] — 2026-12-09

### Added

- Custom app name and Dock icon: `WEBVIEW_CLI_NAME` / `WEBVIEW_CLI_ICON` (PNG path), or `~/.config/webview-cli/name` and `icon.png`. The name is used as the shared window's title and the process name; the Dock hover label still shows the binary name.

## [0.5.2] — 2026-12-09

### Changed

- Shared window: a page added to an existing window no longer takes focus. If the window is in the background the tab arrives unread and the Dock icon bounces once; every added tab plays a soft "Tink".

## [0.5.1] — 2026-12-09

### Fixed

- Explainer pages with the feedback bar no longer open scrolled to the bottom. WKWebView focused the comment box when the window or tab activated; `kit.js` now undoes focus that no click or key press asked for.

## [0.5.0] — 2026-12-09

### Added

- **Shared window (`--tab`).** `webview-cli --tab --url <page> [--session <name>]` opens the page as a tab in one shared window instead of a window of its own. A left sidebar lists every tab with its session name and page title; tabs close individually (× or ⌘W) and switch by click, ⌘1–9 or ⌃Tab. Each call still blocks until its tab returns a result and prints the usual single JSON line, so the agent that opened it wakes when the user acts. Reopening the same page replaces its tab. A background hub behind a per-user Unix socket owns the window and exits after its last tab closes. Without `--tab` nothing changes.
- **Explainer feedback bar.** `Kit.feedback` adds Approve / Request changes with a comment, and optionally a comment box under every section; the page sends one result back to the session. The explainer's `open.sh` uses the shared window when available and labels the tab with the agent session's name.

## [0.4.0] — 2026-12-09

### Added

- **`explainer` skill** (`skills/explainer/`). Agents answer "explain X", "how does Y work", an investigation result, a reconciliation, a decision or a status overview with a one-page visual explainer opened in webview-cli via `file://`, instead of a long terminal reply. Ships a dependency-free component kit (flow, line, bars, waterfall, ledger, table, timeline, steps, options, matrix, status, before/after, per-item review cards that return choices, glossary with hover definitions), a page skeleton, page layouts per use case, `new` / `open` / `shot` scripts and a jsdom smoke test wired into `make test`. `install.sh` now installs both skills.

### Fixed

- **Docs: custom HTML pages open via `file://`.** The webview skill's Mode 4 and `docs/protocol.md` described loading pages with `--url agent://…` plus a stdin `load` command. That path has never worked in `--url` mode (the stdin reader is only started in editor mode, so navigation fails with NSURLError -1100). Mode 4 now documents `file://` pages and points to the explainer skill for explanations. No binary changes.

## [0.3.0] — 2026-12-09

### Changed

- **Dock icon in every mode.** All modes now use the `.regular` activation policy, so every window shows in the Dock and ⌘-Tab. Before, only `--editor` and `--folder` did; an agent-prompt window that opened behind other windows could not be found.
- **Release job binary budget: 300KB → 500KB**, matching the CI gate (the 0.3.0 binary is ~450KB).
- **Binary size budget: 420KB → 500KB** (CI gate). The `--editor` runtime + folder browser pushed the binary to ~450KB; the old 420KB gate had been failing since those merges. README size claims updated from ~290KB to ~450KB — still ~100× smaller than an Electron equivalent.

### Added

- **`--editor <path>` mode** — turns webview-cli into a small native text editor over a directory (or a single file's parent dir):
  - **File navigation** — a lazy-expanding file tree sidebar (dotfiles hidden, dirs first). Click a file to open it.
  - **Syntax highlighting** — a compact dependency-free tokenizer (js/ts, python, go, rust, swift, json, yaml, bash, sql, css, c-like fallback) colors code files in a live editor and fenced code blocks in markdown previews. Always HTML-escaped (XSS-safe).
  - **Markdown preview + link following** — markdown files open with Preview/Source tabs; external `http(s)` links open in the system browser, relative links resolve against the current file and open in the editor.
  - **Frontmatter** — a leading `---` YAML block is surfaced as a metadata block atop the preview (and stays editable in the Source view) rather than vanishing.
  - **⌘P quick-open** — fuzzy-find a file by name/path across the whole tree and open it.
  - **⌘⇧F content search** — grep file contents across the tree (scoped, case-insensitive); results group by file with line numbers, click to open at that line.
  - **Edits save to disk in place** (`⌘S`); the window stays open so you can keep navigating and editing.
  - **Regular app window** — editor mode runs with `.regular` activation policy (Dock icon + ⌘-Tab switcher).
  - **`--comments` flow preserved** — with `--editor --comments`, click a preview block to attach a comment; **Submit** (`⌘↵`) returns `{action:"submit", file, edited_text, comments}` to the agent over stdout and closes, exactly like `--markdown --comments`.
- **Scoped file-I/O bridge** — a `fileOp` WKScriptMessageHandler (`listDir`/`readFile`/`writeFile`/`listAll`/`search`) scoped to the opened root, rejecting `../` and symlink escapes. `listAll` powers ⌘P; `search` powers ⌘⇧F (skips dotfiles + heavy build dirs like `node_modules`, caps walk/results). Also driveable via a `{"type":"fileop",...}` stdin command (the no-GUI CI test seam).
- **Editor test harnesses** — `scripts/editor-runtime-smoke.mjs` (jsdom: tree, open/edit/save, highlighting, links, frontmatter, comments) and `scripts/editor-smoke.sh` (binary: the `fileop` stdin protocol + path-escape rejection against a temp dir), both wired into `make test` + CI.

### Fixed

- **YAML frontmatter in `--markdown` mode** — a leading `---\n...\n---\n` block at the top of the input no longer renders as a stray `<hr>` + a setext `<h2>` containing the YAML keys. It's stripped from the preview while the Source tab still shows it unchanged and `data-src-start` / `data-src-end` annotations on downstream blocks stay anchored to the original line numbers (so comment payloads reference the lines the user actually sees).

## [0.2.0] — 2026-04-17

### Added

- **Markdown review/edit surface** via new `--markdown` CLI mode. Pipe markdown to stdin; a native window opens with a rendered preview, optional comment sidebar + edit tabs; structured JSON returns on stdout.
- **`MarkdownDoc` A2UI component** (`fieldName`, `text`, `allowComments`, `allowEdits`, `allowHtml`, `title`) — composable inside any A2UI form.
- **`--comments` flag**: click any paragraph/code block/heading to attach an inline comment; each carries `source_line_start`/`source_line_end`/`quoted_text`/`body`. Plus a doc-level "Overall comment" field.
- **`--edits` flag**: Preview/Source tabs (`Cmd+/` to toggle), tab-indent in source textarea, `modified` flag in submit payload.
- **`--allow-html` flag**: opt-in escape from default HTML sanitization.
- **GFM tables** with proper styling (collapsed borders, header background, alternating rows).
- **`action.copy`** prop on `Button`: clicking copies literal text to clipboard and flashes "Copied ✓". Composable with `action.name` so the agent can observe the copy.
- **"📋 Copy source" button** in every MarkdownDoc toolbar — copies the current source (respects live edits).
- **HTML sanitizer** strips `<script>`, `<iframe>`, `<object>`, `<embed>`, `<style>`, `<link>`, `<base>`, `<meta>`, all `on*` handlers, and `javascript:` / `vbscript:` / non-image `data:` URL schemes. `srcset` parsed per-candidate. Image `data:` URIs allow-listed to `png|jpeg|gif|webp|bmp|avif;base64,`.
- **Edit menu wired** (`Cmd+C`/`V`/`X`/`A`/`Z`). Previously the `.accessory`-policy app had no `NSApp.mainMenu`, so those shortcuts had nowhere to route — native text selection/copy/paste is now fully functional.
- **Keyboard shortcuts**: `Cmd+/` (toggle Preview/Source), `Cmd+Enter` (submit), `Esc` / `Cmd+W` (cancel).
- **Embedded `marked@12`** as a self-contained UMD (full CommonMark + GFM, including tables). Source-position annotations preserved via `marked.lexer` + byte-offset→line mapping on each top-level token.
- **Runtime JS smoke-test harness** (`scripts/runtime-smoke.mjs` via jsdom + `scripts/check-js-syntax.py` via `node --check`) runs in `make test`. Catches embedded-JS syntax and runtime bugs that `strings $BINARY | grep` never could.

### Changed

- **Binary size: 193KB → ~291KB**. The `193KB` number in the README and "193KB vs Electron's 50MB+" header have been updated accordingly. Story unchanged — still ~170× smaller than Electron.
- **`--help` output** documents the new flags in a "Modes" and "Options" layout.

### Fixed

- HTML sanitizer: closed Unicode-whitespace bypass for `javascript:` schemes (`\u00A0javascript:...` now stripped); `data:image/svg+xml` blocked (was allowed, would execute scripts in certain contexts); extended URL-attr list to include `srcset`, `poster`, `action`, `usemap`, `background`.
- Text selection: mouse-up that ended a selection drag no longer hijacks into opening a comment composer.
- Code-block and table blocks: 💬 pin indicator was clipped by `overflow-x: auto`; now anchored inside those blocks.

## [0.1.3] — 2026-04-17

Council-review cleanup of the `/webview` Claude Code skill. No binary changes.

### Fixed
- **Mode 3 (custom HTML) example was broken** — missing `--url` flag; invocation would exit with usage error. Also replaced the chained `(cmd; cat) | webview-cli` pattern with two-step (write load command to temp file, then invoke with stdin redirect).
- **SKILL.md catalog was missing 3 supported components** — `Checkbox`, `RadioGroup`, `Image` now documented with their key props.
- **Template 4 (confirmation with content preview) had no response-shape example** — added both `proceed` and `back` response variants.
- **Preflight was personal-machine-specific** — removed the `~/dev/fun/webview-cli` build-from-source fallback; preflight now recommends `brew install` on missing binary and explicitly checks `uname -s` for macOS.

### Changed
- **Bash-tool timeout formula is now deterministic**: `bash_timeout_ms = (webview_timeout_sec + 30) × 1000`. Previously "generously". Noted the 600s Bash-tool cap (max webview timeout 540s).
- **Added a canonical Response Format Reference section** to SKILL.md covering all 4 status variants (`completed` / `cancelled` / `timeout` / `error`) and the `context` field.
- **Lifted JSONL escaping rules** (backslash, quotes, newlines) into SKILL.md as a visible callout — was previously buried in templates.md.
- **Workflow step 9 now warns to sanitize form data** before passing to Bash commands (shell-escape, validate format).
- **Trigger description narrowed** — dropped "confirm" (over-matched every `rm -rf` prompt) and "show UI" (too generic). Now specifies "multi-field", "5+ choices", "approval with context", "content review". Skip rule for CI/non-interactive made explicit.
- **"When to use" table clarified** the backward `>30s of thinking` heuristic — now "agent-side computation taking >30s before UI can render".

## [0.1.2] — 2026-04-17

### Added
- `--x`, `--y`, `--screen` CLI flags for precise window positioning (top-left origin, point-based, 0-indexed screen)
- Window ID is emitted to stderr as `[wid] <id>` — enables `screencapture -l <id>` for clean captures
- CSS: multi-line text in `Text` components now preserves newlines (`white-space: pre-wrap`)
- Five screenshots in `media/` showing real agent-UI patterns (deploy approval, PR picker, config form, destructive confirmation, triage)

### Changed
- Diagnostic stderr output on startup: screen list + chosen screen + final window rect. Useful for automation and debugging.

## [0.1.1] — 2026-04-17

### Added
- `RadioGroup` component for A2UI rendering (mutually-exclusive option selection)
- `Image` component for A2UI rendering (remote or agent:// URLs, size control)
- One-command `install.sh` that handles Homebrew tap + formula install + Claude Code skill install + smoke test
- Codex / Gemini / MCP integration examples (`examples/openai-codex-tool.md`)
- README rewritten around agent-native usage (skill-first, not raw JSONL)

### Fixed
- Form-data collection now correctly handles radio button groups (only checked option contributes)

## [0.1.0] — 2026-04-17

Public launch. First stable release.

### Added

- Single-file Swift CLI wrapping `WKWebView` for AI agent workflows
- Three modes of operation:
  - `--url <url>` to open any URL (http/https/file/agent)
  - `--a2ui` to read A2UI v0.8 JSONL from stdin and render with the built-in renderer
  - Stdin `load` command for piping custom HTML resources via `agent://` scheme
- A2UI renderer supporting 9 components: `Text`, `TextInput`, `Button`, `Column`, `Row`, `Card`, `Select`, `Checkbox`, `Divider`
- Stdout JSON protocol: `{"status":"completed","data":{...}}` / `cancelled` / `timeout` / `error`
- Exit codes: `0` completed, `1` cancelled, `2` timeout, `3` error
- `WKScriptMessageHandler` bridge for `complete` and `ready` events
- `applicationWillTerminate` safety net: emits `cancelled` on SIGTERM
- Escape key and `Cmd+W` both emit `cancelled`
- Homebrew tap at `giannimassi/homebrew-tap`
- `/webview` skill for Claude Code agents with templates for approval, select, form, and confirmation patterns

### Performance

- 193KB binary (no runtime dependencies beyond macOS system frameworks)
- ~180ms cold-start on Apple Silicon (spawn → page rendered)
- macOS 12+ (Swift runtime ships with OS, no bundled libswiftCore)

### Known limitations

- macOS-only — no Linux or Windows port
- No data-binding expressions (`dataModelUpdate` not fully supported)
- No `--css` custom-theme flag (opinionated defaults only)
- No persistent cookie storage across invocations
- No code signing or notarization — Gatekeeper will warn on first open unless installed via brew
