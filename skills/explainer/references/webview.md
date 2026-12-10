# webview-cli: what a page can and cannot do

Applies to webview-cli 0.5 and later (source: this repo's `src/main.swift`).

## Open pages as `file://`, never `agent://`

Always use `webview-cli --url "file:///abs/dir/index.html"`.

`--url agent://…` with a stdin `load` command has **never worked in any release**. The `--url` branch never starts the stdin reader (it is only started in editor mode), so the resource map is empty and the load fails with NSURLError -1100.

## Capabilities (all tested)

| | |
|---|---|
| Sibling files (`kit.css`, `kit.js`, images) | load, also from parent dirs and other trees by absolute path |
| `fetch()` / XHR of a local file | **fails** (`TypeError: Load failed`). Put data inline in a `<script>` block |
| Network / CDNs | allowed, but pages must work offline, so vendor or inline everything |
| `alert` / `confirm` / `prompt` | **silently ignored**. Build any dialog into the page |
| `<a href>` to another page | **navigates the window away with no back button**. `kit.js` guards every link: http(s) goes to `openExternal` (system browser), and anything else that isn't `#anchor` is blocked |
| `target=_blank` | does nothing (no UI delegate) |
| Escape | **reserved**: it closes the window (`cancelled`, exit 1). Never bind it |
| Dark mode | follows the system appearance through `prefers-color-scheme`. The kit tokens use `light-dark()`. `#dark` / `#light` in the URL forces one for testing |
| JS errors | printed to stderr as `[js-error] msg at url:line`. WebKit sanitises errors from `file://` pages to `Script error. at :0` in `[js-error]` lines, with no message or line. **Keep stderr**: there is no inspector |
| Ready signal | `Kit.ready()` posts `ready`, which prints `[ready]` on stderr and proves the script ran to the end |
| Window | `--title`, `--width`, `--height`, `--timeout <s>` (0 = none). Undocumented: `--x`, `--y`, `--screen <n>`. The window id is printed on stderr as `[wid] <n>` |
| Focus | single-window mode activates the app on every launch: **each window steals focus**. In the shared window (`--tab`) only the first page comes to the front; later pages arrive as tabs without taking focus or switching the tab being read (unread ●, a soft "Tink", one Dock bounce when in the background), so opening several pages is safe |
| Tabbable elements | **don't add `tabIndex` to inline elements** (terms, badges). When the window or tab activates, WKWebView focuses a field and scrolls the page to it, so the page opens mid-way. `kit.js` undoes any focus that no click or key press inside the page asked for (it restores the scroll position), so kit controls and `Kit.feedback` are safe; hand-written pages that skip `kit.js` are not |

## Exit contract

stdout gets exactly one JSON line, then the process exits.

| How it ended | stdout | exit |
|---|---|---|
| Page posted `complete` | `{"status":"completed","data":{…}}` | 0 |
| User closed the window, pressed Escape or Cmd-Q | `{"status":"cancelled"}` | 1 |
| Shared window (`--tab`): user closed the tab, or the same page was reopened | `{"status":"cancelled"}` | 1 |
| `--timeout` elapsed | `{"status":"timeout"}` | 2 |
| Load failed | `{"status":"error","message":"…"}` | 3 |

For a read-only explainer, `cancelled` (exit 1) is the **normal** outcome. It means the user read it and closed it.

**Shared window (`--tab`, webview-cli 0.5+).** Pages from every session open as tabs of one window owned by a background hub. Escape does nothing there (closing a tab is ⌘W or ×). After `complete` the tab stays open, marked "✓ sent". If your process dies, the tab stays readable but is marked "detached" and further clicks are not sent. `[ready]` and `[js-error]` lines go to the hub log (`$TMPDIR/wvcli-<uid>/hub.log`), not to your stderr, so self-check with `shot.sh`, which renders headless.

## Running it without blocking the agent

`scripts/open.sh` handles this. The raw form:

```bash
webview-cli --url "file://$DIR/index.html" --title "…" --width 1100 --height 860 --timeout 0 \
  > "$DIR/result.json" 2> "$DIR/stderr.log"
```

- **Claude Code:** run it with `Bash(run_in_background: true)`. The agent keeps working and is notified when the window closes.
- **Foreground:** Bash's 600 s cap limits `--timeout` to about 540 s.
- **Other agents (Codex, Gemini):** append `&` and read `result.json` later.

## Previewing your own page (self-check)

Render the page offscreen, with nothing on screen and no change of focus:

```bash
webview-cli --url "file://$D/index.html" --width 1100 --height 860 --timeout 7 --snapshot shot.png
```

`scripts/shot.sh <dir>` does it and prints `ready` and the `[js-error]` lines. With an older webview-cli (no `--snapshot`) it falls back to a short-lived window captured with `screencapture -l <wid>`. Look at the PNG. Collisions, empty bands and clipped labels only show up visually.

## Known bugs

These don't affect `file://` pages:
1. `--url agent://` never reads stdin.
2. The first navigation fires before stdin would be read.
3. Stdin lines aren't buffered across pipe reads.
4. The MIME map lacks jpg, webp, gif, woff2 and ico.
