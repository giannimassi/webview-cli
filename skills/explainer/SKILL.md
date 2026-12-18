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

- **Use the Kit cheat sheet below.** Open `assets/gallery.html` only for a component it doesn't list.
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

**Iterating** (fixes from the shot, or the user's "remove what we completed"): patch `index.html` with Edit (or a scripted replace) and re-run shot.sh. Before a reopen, go through shot.sh's `sections` outline (see "Reopening after the reader answered"). Write the whole file only when rewriting most of the page. Keep the same page; don't start a new one.

### 6. Deliver
Open the window in the background, in the same turn as the short chat reply:

```bash
"$S/scripts/open.sh" "$D"     # Claude Code: Bash run_in_background: true
```

With webview-cli 0.5 or later the page opens as a **tab in one shared window**, labelled with this session's name (from `EXPLAINER_SESSION`, the Claude Code job name, or the folder). Reopening the same page after editing it replaces its tab: the earlier background open.sh then exits 0 with `{"status":"replaced"}` and leaves `result.json` to the new run, so that completion is not an error and needs no action. When the user acts, the background command exits with the page's payload and you are notified: read `$D/result.json` and act on it. `EXPLAINER_WINDOW=single` forces a window of its own.

The chat reply is 1–3 lines: what the window shows, the page path, anything that needs an answer. Don't restate the page in chat.

**Read-only page:** the window closing (`exit=1`, `cancelled`) is the normal outcome.

**Read-only page that waits (not a display tab):** end it with `Kit.reply` so the reader can answer back. A display tab (`EXPLAINER_DISPLAY=1`) returns right after load, so nothing could receive a reply: leave `Kit.reply` off those. When the result is `{"action":"reply","comment":"…"}`, read `comment` and act on it like a message from the user in chat.

**Page with `Kit.review`:**
- A card that asks for a gated action (merge, deploy to prod, sending something outbound) gets `default: null`, so Apply needs an explicit pick. A preselected safe default cannot distinguish a real "no" from Apply pressed on the default.
- The payload arrives in `result.json` / stdout as `{"status":"completed","data":{…}}`. Act on it, and restate the choices in chat.
- Read `comment` too (the footer's "Anything else?" box, `""` when empty). It can arrive on cancel as well, and it may change how the picks should be applied.
- Before anything destructive, list the exact targets first.
- A window's Apply click is the user's answer **to that page's question only**. It doesn't approve anything else.
- When a page explains work that waits on the reader (a plan, a design, a proposal), it is one `Kit.review` page in the session slot: the explanation first, every decision as a card, and a final Proceed card (`default: null`). Never a display-only tab (`EXPLAINER_DISPLAY=1`) for it: the reader can neither answer nor proceed from one.

**Pages that name a PR:** read it right before opening the page (`gh pr view <n> --json state,mergeStateStatus,reviewDecision,statusCheckRollup`), never from memory. In Claude Code with a PR watcher installed, that read also has the watcher report merges and closes to the session, so the page can be reopened when they happen.

**Standard cards.** Two questions come up on almost every page; use these shapes so the reader sees the same card each time:
- *A PR to land:* one card per PR, titled `Merge <repo>#<n> — "<PR title>"?`, evidence for CI, reviews and mergeability with the time you checked them, choices `merge` (Merge), `merge-release` (Merge and release to production, on repos that release separately) and `hold` (Hold), `default: null`. When you learn it merged or closed (a PR watcher, a later read), reopen the page without that card.
- *Work that is finished:* a Results page ends with `{id:'session', title:'Close this session?', choices:[{value:'close', label:'Close it'}, {value:'keep', label:'Keep it open'}], default:'close'}`. On `close`, stop and don't reopen the page; whatever arranges the window can remove the session.
- *A fix that is not on prod yet:* never offer the close card while the ticket's fix has not reached production, unless the reader asked for it. End the page with the card for the release that ships it (the Release PR, titled like a PR to land, choices `merge-release` and `hold`, `default: null`), and offer the close card only after the prod deploy is checked. *(Gianni, 2026-12-16, PORTAL-706: "we didn’t deploy this to prod right? Why should we close this then?")*

**Iterating:** patch the page (step 5) and run open.sh again: it replaces the tab. open.sh first keeps the previous page and its answer in `turns/`, and `Kit.turns` lists them, so iterate in the same folder for the same thread; a new folder loses the history.

**Reopening after the reader answered:** the page opens with `<section id="since"><h2>Since your last answer</h2>…</section>`. It states the pick, quotes any note or comment verbatim, says how you read it (a note often narrows or changes the pick), and says what you did. The page ends with `<section id="turns"></section>` and `Kit.turns('turns')` (the starter has both), so the reader can open each earlier turn: the decision, the note, the page as it was, and what happened next. The `since` text becomes that "what happened next" line.

**Every section, not just the ones you edited:** before each reopen, run shot.sh and go through every line of the `sections` outline it prints (each `<section id>` with its `<h2>`). Delete a section about work that is now done (a step the reader already took, a key already saved, a PR already merged), or rewrite it to the current state. A line marked `unchanged since the reader last saw it` is static text you did not touch since the last open: re-read it against the current state before the page ships. Sections filled by `Kit.*` calls are listed but never marked, so check their data in the script too. *(Gianni, 2026-12-18, PORTAL-684: a "Google: only the key is left" section survived seven reopens after the key was saved; "didn't we already do the google key??")*

### Slots, display and groups

With a 0.6+ shared window hub, `open.sh` accepts opt-ins: `EXPLAINER_SLOT` reuses a stable tab within the session, `EXPLAINER_DISPLAY=1` opens a display-only page and returns after load, and `EXPLAINER_GROUP` requests a group for a new tab (ignored on pages with `Kit.review` or `Kit.feedback`: a question always goes to the inbox). Unset means the old behaviour. Older binaries or running hubs ignore these vars with one stderr warning; close an older hub once after upgrading. Reusing a slot replaces its prior waiting client (it exits 0, status `replaced`), so keep all pending questions on one page.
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

## Kit cheat sheet (`kit.js`, global `Kit`)

Exact shapes of the common calls (checked by `tests/smoke.mjs`). Each takes `(elOrId, data)`; strings are escaped, `{html:'…'}` cells are trusted markup. For the rest, open `assets/gallery.html`: `waterfall` (money bridge, flags totals that don't tie), `ledger` (line items, running total), `matrix` (trade-offs, ≤5 options), `status` (items × stages, waiting on you / others), `beforeAfter` (change delta + "did not change"), `live`.

```js
Kit.kpis('k', [{v:'42 ms', l:'p95 latency', d:'+8 vs last week', c:'up'}]);  // c: up|down|flat
Kit.flow('f', {nodes:['Client','API','DB'], edges:['HTTPS','SQL'], hi:2, off:0});  // edges: n-1 labels; hi = failing/changed node index, off = skipped
Kit.bars('b', [{l:'checkout', v:42, unit:' ms', hi:true}]);  // unit defaults to ' s'
Kit.line('l', {x:['Mon','Tue','Wed'], unit:'%', series:[{n:'errors', v:[1,4,2], hi:true}],
  band:{lo:0, hi:2, label:'normal'}, events:[{i:1, label:'deploy'}], note:{i:1, t:'spike'}});
Kit.table('t', {head:['PR','Cost','State'], rows:[['repo#1 — "Fix login"', 3, {html:'<b>open</b>'}, 'https://example.com/pr/1']],
  num:[1], total:true, links:{0:3}});  // num: right-aligned, summed by total; links: column -> index of its URL cell (may sit past head)
Kit.steps('s', [{title:'Migrate', state:'done'}, {title:'Backfill', state:'active', note:'60%', detail:'more'}]);  // done|active|blocked|todo|skip
Kit.timeline('tl', [{t:'09:12 UTC', h:'Deploy', s:'v1.4 to prod', k:'key'}]);  // k: key|bad
Kit.options('o', [{n:'Option A', tag:'Recommended', pick:true, rows:[['Cost','low'], ['Risk','none']]}]);
Kit.review('r', {items:[{id:'pr-1', title:'Merge repo#1', subtitle:'CI green', img:'',
    evidence:[{ok:true, text:'tests pass'}, {ok:false, text:'no human review'}],
    choices:[{value:'merge', label:'Merge', hint:'ships today', weight:1}, {value:'hold', label:'Hold', weight:0}],
    default:null, disabled:[]}],  // default: a choice value to preselect; null/absent = Apply needs a pick
  oneAtATime:false, unit:' PRs'});  // weight + unit: running total in the footer
// -> {action:'apply'|'cancel', decisions:{id:'value'}, notes:{id:'text'}, comment:'', labels:{id:'chosen label'}, titles:{id:'item title'}}; values come back as strings
Kit.feedback('fb', {sections:true});  // -> {action:'approve'|'changes', comment, comments:{heading:text}}
Kit.reply('rp', {placeholder:'Reply to this session', label:'Send'});  // -> {action:'reply', comment}
Kit.turns('tn');  // data defaults to window.TURNS from turns/turns.js (open.sh writes it); hidden when empty. One entry:
Kit.turns('tn', [{n:1, openedAt:'2026-12-14T10:00:00Z', title:'Pick a cooldown', status:'completed', action:'apply',
  decisions:{c:'a'}, labels:{c:'Shared 15 min'}, titles:{c:'Cooldown'}, notes:{c:'only if cheap'}, comment:'',
  since:'', page:'turns/001/index.html'}]);  // status: completed|cancelled|unknown; since: that page's #since text
Kit.glossary('g', {'p95':'95th percentile latency'});  // also arms every <dfn data-term="p95">
Kit.ready();  // last line: shot.sh reports ready: yes
```

CSS-only pieces:
- `.verdict.ok|risk|note` (the pill)
- `.callout.risk|ok|note`: an icon plus one content block (bare text falls back to a plain paragraph):
  `<div class="callout note"><svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="currentColor"/></svg><div><strong>Title</strong>Text</div></div>`
- `.badge.known|inferred|hypothesis|you`
- `.duo` (text beside its graphic)
- `<details>` evidence

## webview facts that bite

The full details are in `references/webview.md`.
- Use `file://` only. `agent://` + stdin never worked.
- No `alert`/`confirm`, no local `fetch`, Escape closes the window, and a plain link would navigate away (the kit guards links).
- stderr `[js-error]` lines are the only debugger.
- Exit codes: 0 completed with a payload or replaced by a newer open (`replaced`), 1 closed, 2 timeout, 3 load error. `result.json` is empty while a page waits and only ever holds the answer of the latest open. If a background open.sh prints a `completed` result that `result.json` does not hold (answered just as you reopened), act on the printed one.

## Non-macOS or no webview-cli

Build the same folder and give the path. It opens in any browser, the link guard falls back to normal links, and `Kit.review` shows its payload on the page instead of posting it.
