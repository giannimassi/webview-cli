---
name: explainer
description: Present an explanation as a rich, visual one-page HTML explainer in a native macOS window (webview-cli). Use it, without asking first, whenever the user asks to explain or understand something with more than about three moving parts. Triggers include "explain", "how does X work", "walk me through", "why did X happen", "what's up with", an investigation or triage result, a billing or revenue reconciliation, a PR or change explainer ("can I own / merge this"), a decision between options, a status overview ("what's blocked / on me"), a metric or data breakdown, a batch of items to decide one by one, and "make me a page / web explainer / something I can share". Also use it when a final answer would otherwise be a long terminal message full of tables and numbers. Not for one-line answers or simple definitions ("what is app check?" gets two terminal lines), and not for markdown or doc review (use /webview --markdown for that).
---

# Explainer

Answer with a page, not a wall of text. The page is a **rich single-page HTML document**: verdict first, one visual that carries the claim, evidence one click away. It opens in a webview-cli window and can also return the reader's decisions. The chat reply becomes two lines that point at the window.

Why: the reader is usually one busy engineer who reads the page once, often to decide something. Undefined jargon and walls of text cost them more than anything else; a verdict first and one visual that carries the point save them the most.

## When to open a page (and when not to)

| Open a page | Answer in the terminal |
|---|---|
| Investigation or triage result | One fact, one number, a yes/no |
| How a system, flow or lifecycle works | Definition of a single term |
| Money / account reconciliation | A status line ("CI is green") |
| PR or change explainer | Follow-up to a page already open: update the page instead |
| Decision between options, approval with context | |
| Status of many items, "what's on me" | |
| Metric or data analysis | |
| Batch of items to decide one by one | |

Every launch steals focus, so open **one window per explanation**, deliberately.

## Procedure

### 1. Classify, then read the matching section
Pick one archetype and read its section in `references/archetypes.md`, plus the shared parts at the end of that file (visual-form chooser, text rules, interaction rules), which apply to every page:
- A investigation
- B how-X-works
- C change/PR
- D money
- E decision
- F status
- G batch review
- H metric
- I for-others

Two archetypes means two pages.

### 2. Get the facts right before designing
- Verify every number against its live source (database, billing system, logs, the current code), not against a note.
- Mark each fact: verified (`.badge.known`), inferred (`.badge.inferred`) or unproven (`.badge.hypothesis`).
- Totals must sum. `Kit.waterfall` and `Kit.ledger` show a red banner when they don't, so fix the data rather than hiding it.
- Delegate noisy data sweeps to subagents. The page needs conclusions plus the evidence that backs them.

### 3. Plan in four lines (write them down first)
1. **H1, stated as a claim:** at most 15 words, states the verdict. Never a topic label.
2. **Verdict strip:** the pill (`ok` / `risk` / `note`) and 2–4 KPIs, each with a unit and a comparison.
3. **Carrying visual:** the one diagram or chart that proves the H1, with the key mark annotated.
4. **What now:** at most 3 actions, each naming who acts. If the reader must decide, use `Kit.review` (one card per question; a single yes/no is one card with two choices). If the reader must sign off on a plan, draft or report, use `Kit.feedback` (Approve / Request changes with a comment, optional comments per section).

If you can't write line 1, you don't understand the topic yet. Go back to step 2.

### 4. Build the page in one call
Every extra turn re-reads the whole session, so build in one Bash call: create the folder, write the page, screenshot it. Then Read the PNG.

```bash
S=<this skill's directory>   # e.g. ~/.claude/skills/explainer
D=$("$S/scripts/new.sh" <short-slug> [base-dir] - <<'HTML'
<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Claim</title>
<link rel="stylesheet" href="kit.css"><script src="kit.js"></script></head>
<body><main class="wrap">
<header class="top"><div><span class="verdict risk">Risk</span><h1>Claim</h1><p class="lede">Context</p></div><div id="kpis"></div></header>
<figure><div class="fig" id="picture" role="img" aria-label="…"></div><figcaption>What to see</figcaption></figure>
<section id="next"><h2>Section heading as a claim</h2>…</section>
</main><script>
const DATA = {kpis:[…], flow:{…}};
Kit.kpis('kpis', DATA.kpis); Kit.flow('picture', DATA.flow);
Kit.ready();
</script></body></html>
HTML
) && "$S/scripts/shot.sh" "$D"
```

`new.sh` prints `${EXPLAINER_DIR:-~/explainers}/<date>-<slug>/`, holding `index.html`, `kit.css` and `kit.js`: self-contained, works offline. `-` reads the page from stdin (without it you get `assets/starter.html`). It never overwrites an existing page.

- **Copy, don't invent.** Open `assets/gallery.html` and copy the components you need: every `Kit.*` component, rendered with realistic sample data and labelled with the function that makes it. The API is summarised below.
- **Data lives inline** in the page's `DATA` object. `fetch()` of local files fails on `file://`.
- **Define every term the reader may not know.** Wrap it once as `<dfn data-term="…">` and add it to `Kit.glossary`.
- **Link every PR, ticket, invoice and dashboard** with full `https://` URLs. The kit routes them to the system browser.
- **Name PRs with their title**, e.g. `repo#123 — "Fix login redirect"`, not a bare number.
- **Pages for other people:** no local paths, no author coaching, no private material.
- **Optional checks if available.** In Claude Code, the `dataviz` skill has chart heuristics and a palette validator. The artifact guide topics `design` and `diagrams` (claude-artifacts MCP) have layout and diagram rules. The kit already follows them, so the page doesn't depend on them.

### 5. Look at it before showing it
Read `$D/shots/1100.png`. shot.sh renders headless (no focus change), writes a 1x PNG of one viewport, so it shows only the first screen. More views: `"$S/scripts/shot.sh" "$D" 640` (narrow), `… 1100 860 dark`, and `… 1100 860 <section-id>` to scroll to a section (give each `<section>` an `id`).

Fix what you see: overlapping labels, clipped text, empty bands, a visual that doesn't prove the H1, anything that needs a click to understand.

`ready: NO`, any `[js-error]` or a `syntax-error: index.html:<line>` line means the page is broken. Fix it before showing it.

**Iterating** (fixes from the shot, or the user's "remove what we completed"): patch `index.html` with Edit (or a scripted replace) and re-run shot.sh. Write the whole file only when rewriting most of the page. Keep the same page; don't start a new one.

### 6. Deliver
Open the window in the background, in the same turn as the short chat reply:

```bash
"$S/scripts/open.sh" "$D"     # Claude Code: Bash run_in_background: true
```

With webview-cli 0.5 or later the page opens as a **tab in one shared window**, labelled with this session's name (from `EXPLAINER_SESSION`, the Claude Code job name, or the folder). Reopening the same page after editing it replaces its tab. When the user acts, the background command exits with the page's payload and you are notified: read `$D/result.json` and act on it. `EXPLAINER_WINDOW=single` forces a window of its own.

The chat reply is 1–3 lines: what the window shows, the page path, anything that needs an answer. Don't restate the page in chat.

**Read-only page:** the window closing (`exit=1`, `cancelled`) is the normal outcome.

**Read-only page that waits (not a display tab):** end it with `Kit.reply` so the reader can answer back. A display tab (`EXPLAINER_DISPLAY=1`) returns right after load, so nothing could receive a reply: leave `Kit.reply` off those. When the result is `{"action":"reply","comment":"…"}`, read `comment` and act on it like a message from the user in chat.

**Page with `Kit.review`:**
- A card that asks for a gated action (merge, deploy to prod, sending something outbound) gets `default: null`, so Apply needs an explicit pick. A preselected safe default cannot distinguish a real "no" from Apply pressed on the default.
- The payload arrives in `result.json` / stdout as `{"status":"completed","data":{…}}`. Act on it, and restate the choices in chat.
- Read `comment` too (the footer's "Anything else?" box, `""` when empty). It can arrive on cancel as well, and it may change how the picks should be applied.
- Before anything destructive, list the exact targets first.
- A window's Apply click is the user's answer **to that page's question only**. It doesn't approve anything else.

**Iterating:** patch the page (step 5) and run open.sh again: it replaces the tab.

### Slots, display and groups

With a 0.6+ shared window hub, `open.sh` accepts opt-ins: `EXPLAINER_SLOT` reuses a stable tab within the session, `EXPLAINER_DISPLAY=1` opens a display-only page and returns after load, and `EXPLAINER_GROUP` requests a group for a new tab. Unset means the old behaviour. Older binaries or running hubs ignore these vars with one stderr warning; close an older hub once after upgrading. Reusing a slot cancels its prior waiting client, so keep all pending questions on one page.
open.sh also writes `EXPLAINER_GROUP` to `$D/.group` (removed when unset), so a tool arranging the window knows which group a waiting page asked for, even after the hub moved it to its inbox.

## Universal page skeleton

```
[pill]  H1: the verdict as a claim (≤15 words)        | KPI | KPI | KPI |
lede: 1–2 sentences of context (assume the reader doesn't know why it was built)
┌─ carrying visual (flow / waterfall / annotated line / status / before-after) ─┐
└──────────────────────── caption: what to see in it ───────────────────────────┘
What now (≤3, each with an owner)          ← or Kit.review cards + sticky footer
## Section heading that is itself a claim   (3–6 sections, each ≤3 short paragraphs + a visual)
## Evidence  ▸ details (SQL + output)  ▸ details (log lines)  ▸ details (source refs)
Glossary (terms used above)
```

- Above the fold (~600px of 900): pill, H1, KPIs, the carrying visual.
- `<details>` only for evidence, at most 2 levels, and the summary line states its result ("3 duplicate rows in invoices (SQL + output)").
- More than about 3 screens means two topics: split it.

## Kit API (`kit.js`, global `Kit`)

Every function takes `(elOrId, data)`. Strings are escaped. Charts draw at real pixel size and redraw on resize.

The full data shapes and a live example of each are in `assets/gallery.html`.

| Function | Use for |
|---|---|
| `kpis` | 2–4 headline numbers with unit and delta |
| `flow` | request path / architecture / causal chain; `hi` = the failing or changed node, `off` = skipped |
| `line` | trend; `band` = normal range, `events` = deploys or incidents as vertical rules |
| `bars` | ranking or contributors, one highlighted |
| `waterfall` | money bridge from start to end; flags totals that don't tie out |
| `ledger` | line items with running total and source refs; `expectTotal` flags a mismatch |
| `table` | general table: `num` columns right-aligned, `total` row recomputed, `links` maps a column to its URL column |
| `timeline` | events in time (UTC), key and bad markers |
| `steps` | plan / sequence with done / active / blocked / todo and "you are here" |
| `options` | decision: 2–4 option cards, the pick marked |
| `matrix` | trade-off matrix, ≤5 options as columns, "differences only" toggle |
| `status` | many items × stages, split into "waiting on you" and "waiting on others" |
| `beforeAfter` | PR or change delta, plus the "did not change" regression guard |
| `review` | decide item by item: preview, evidence, `default:null` (or absent) for no preselection, otherwise a preselected choice; notes, an optional general comment in the footer, running total, Apply / Cancel → `{action:"apply" or "cancel", decisions:{id:value}, notes:{id:text}, comment}` (empty objects on cancel; `comment` is the trimmed footer text, `""` when empty, sent on both); `oneAtATime:true` for one card at a time |
| `feedback` | sign-off: sticky footer with a comment, Approve, Request changes (needs a comment); `sections:true` adds a comment box under every h2 → `{action:"approve" or "changes", comment, comments:{heading:text}}` |
| `reply` | read-only pages: sticky footer with a textarea and Send, so the reader can answer the session that opened the page; `placeholder` and `label` override the defaults ("Reply to this session", "Send"). Empty text is refused inline. Sends once → `{action:"reply", comment}`; closing without sending stays `cancelled` |
| `glossary` | term list. Also activates hover definitions on every `<dfn data-term>` |
| `ready()` | takes no arguments; last line of the page script: proves it ran (`ready: yes` in shot.sh) |

CSS-only pieces:
- `.verdict.ok|risk|note` (the pill)
- `.callout.risk|ok|note` (an icon box). It is a two-column grid, so it needs an icon and one content block: `<div class="callout note"><svg …></svg><div><strong>Title</strong>Text</div></div>` (copy it from the gallery). Bare text inside the box falls back to a plain paragraph.
- `.badge.known|inferred|hypothesis|you`
- `.duo` (text beside its graphic)
- `<details>` evidence

## webview facts that bite

The full details are in `references/webview.md`.
- Use `file://` only. `agent://` + stdin never worked.
- No `alert`/`confirm`, no local `fetch`, Escape closes the window, and a plain link would navigate away (the kit guards links).
- stderr `[js-error]` lines are the only debugger.
- Exit codes: 0 completed with a payload, 1 closed, 2 timeout, 3 load error.

## Non-macOS or no webview-cli

Build the same folder and give the path. It opens in any browser, the link guard falls back to normal links, and `Kit.review` shows its payload on the page instead of posting it.
