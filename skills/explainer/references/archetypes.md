# Archetypes: page structure and visual forms

Pick one archetype. If a page needs two, it is two pages. Each section lists the order of sections, the visuals that carry it (by `Kit.*` component), and what to avoid. The universal skeleton in SKILL.md always applies on top.

Sources behind these rules:
- Google SRE postmortems
- the C4 model
- NN/g (progressive disclosure, comparison tables, F-pattern, preattentive attributes)
- Shneiderman ("overview first, details on demand")
- Segel & Heer (narrative visualization)
- Tufte (sparklines, small multiples, layering)
- Few (bullet graphs, dashboards)
- Knaflic (action titles)
- Bret Victor (explorable explanations)
- Ciechanowski (colour-linked prose)

---

## A. Investigation: incident, anomaly or security hole

**H1:** the cause stated as a claim. Example: "Checkout 502s for 41 min: config push dropped DB pool". If the cause is unproven, the H1 says "likely" and the page carries a `.badge.hypothesis`.

**Order:**
1. Impact KPIs: who, how long, how much.
2. Carrying visual.
3. The cause chain.
4. Fix status and action items, each with an owner.
5. Timeline detail.
6. Blast-radius table.
7. Evidence.

**Visuals:**
- `Kit.flow` for the request path, with the failing hop highlighted (`hi`) and skipped steps dimmed (`off`).
- `Kit.timeline` in UTC with the milestones marked: outage begins, detected, mitigated, resolved.
- `Kit.line` for the metric that showed it, with the incident window as `events`.

**Security holes:** add a "what an attacker can do" sentence and a "who is exposed, since when" table. For security, severity is golden-path impact: "if exploited, what breaks".

**Avoid:**
- narrating the timeline before the cause
- blame-shaped wording
- stating an unproven cause as fact

## B. How X works: system, concept or term

**H1:** the mental model in one sentence. Example: "Usage is billed hourly from proxy logs, not from the API".

**Order:**
1. One-sentence purpose.
2. The diagram at one zoom level.
3. A numbered walk-through whose step numbers match the arrows.
4. Lifecycle or state.
5. "Where it breaks / what to watch".
6. Component details in `<details>`.
7. Glossary.

**Visuals:**
- `Kit.flow` with a specific verb and protocol on every arrow ("writes rows to", "POST /v1/usage"), never "uses".
- `Kit.steps` for the main flow.
- `Kit.table` keyed by the raw enum or status values the reader will grep for (the Stripe lifecycle move).

**Rules:**
- Build simple to complex.
- Hide parts that are irrelevant to the question.
- Colour-link terms in the prose to their diagram boxes.

**Avoid:**
- mixing zoom levels
- drawing every service when the question is about one flow
- any undefined term (`Kit.glossary` plus `<dfn data-term>`)

## C. Change or PR explainer: "can I own or merge this"

**H1:** the behaviour change from the user's or system's side. Example: "Expired tokens now 401 instead of silently refreshing".

**Order:**
1. Verdict pill: mergeable / one concern / blocked.
2. Before and after.
3. What did NOT change (the regression guard).
4. Architecture and flow, if new.
5. Edge cases and how each is handled.
6. How it was tested (evidence).
7. "Owning this": where to look when it breaks.
8. Files changed.
9. Full diff detail.

A proven order for a large PR: Why → Architecture → Data model → Lifecycle → Edge cases → Tested → Owning this PR.

**Visuals:**
- `Kit.beforeAfter` with the `unchanged` list.
- `Kit.flow` with the changed edges highlighted.
- `Kit.table` of files → what changed.
- `Kit.timeline` for sequencing across deploys.

**Rules:**
- Lead with any doubt about correctness, in its own callout, before the review status.
- Refer to PRs as `<repo>#<n> — "<title>"`, linked.

**Avoid:**
- the raw diff above the fold
- showing only the happy path

## D. Money, billing or account reconciliation

**H1:** the explained total. Example: "$4,210 = plan $2,105 + overage $1,890 + tax $215".

**Order:**
1. Total and delta KPIs.
2. Waterfall.
3. Ledger that sums.
4. Anomalies, each with its source record.
5. Which source is authoritative.
6. Engineering action vs finance/sales action.
7. Source records in `<details>`.

**Visuals:**
- `Kit.waterfall` (it flags a total that does not tie out, so never hide that banner, fix the data).
- `Kit.ledger` with `ref` / `refUrl` pointing at the source record (invoice, charge, ledger row).
- `Kit.timeline` for the life of a subscription or invoice.

**Rules:**
- Every number has a unit, a period and a gross/net label.
- Totals sum exactly.
- Separate "I verified this in the system of record" (`.badge.known`) from "inferred from a note" (`.badge.inferred`).
- Write for an engineer, not an accountant: define each finance term once with `<dfn>`.

**Avoid:**
- rounded numbers that don't sum
- pies
- mixing gross and net

## E. Decision between options

**H1:** the recommendation plus the ask. Example: "Approve B: same cost, removes the cron. Reversible in a day".

**Order:**
1. Option cards with the pick marked.
2. Trade-off matrix.
3. Risks and how to reverse them.
4. What would flip the decision.
5. FAQ.
6. Numbers in `<details>`.

**Visuals:**
- `Kit.options` (2–4 options).
- `Kit.matrix` (at most 5 options, a "differences only" toggle).
- A 2×2 only for two continuous criteria.

**Interaction:** if the user must answer, use `Kit.review` with one item per question. Readers answer in shorthand ("1 b, 2 c"), so number the questions and letter the choices.

**Avoid:**
- false balance (state the pick)
- more than 5 options
- sentences in cells

## F. Status: what's done, in flight, and waiting on whom

**H1:** the exception count. Example: "3 of 24 blocked; 1 is waiting on you".

**Order:**
1. Waiting on you.
2. Waiting on others (named).
3. In flight.
4. Grid.
5. Done, collapsed.

**Visuals:** `Kit.status` (it builds the two exception lists itself), or `Kit.steps` for one linear plan.

**Rules:**
- Every item links to its PR or ticket.
- Items that are done but awaiting merge or deploy are grouped apart, so the reader can set them aside.

**Avoid:**
- green items at the same weight as red
- colour as the only signal

## G. Batch review: decide item by item

**H1:** what is being decided and the default outcome. Example: "13 copies, all identical to Drive: deleting them frees 135 GiB".

**Order:**
1. A one-paragraph lede that corrects the premise if needed.
2. `Kit.review` cards.
3. A sticky footer with the running total and Apply/Cancel.

**Rules:**
- Preselect the recommended choice on every card.
- Disable choices the evidence rules out, and say why.
- Each card shows the evidence behind the recommendation (✓/✗ lines) and a preview (a thumbnail, a snippet, a screenshot).
- Use `oneAtATime:true` when each item needs reading, not just scanning.

**Return:** the JSON payload comes back on stdout. Act on it. Before anything destructive, list the exact targets first.

## H. Data or metric: "is it real"

**H1:** the verdict on the move. Example: "Signups -18% since Dec 2: real, EU only".

**Order:**
1. Annotated chart.
2. Checks performed: an independent source agrees, deploy boundaries, seasonality, the correct time range.
3. Breakdown by segment.
4. Caveats.

**Visuals:**
- `Kit.line` with `band` (the normal range) and `events` (deploys).
- Small multiples: several `Kit.line` with the same y range.
- `Kit.bars`, sorted, for contributors.

**Rules:**
- Count first: say whether it is a real problem before analysing it.
- Patterns are questions, not bug claims, until confirmed.

**Avoid:**
- cumulative series shown as recent change
- dual axes
- legends (label the lines directly)

## I. For others: a meeting, a teammate, a share

Use the archetype the content calls for. Then:
- No local paths, no author coaching, no private material. State only what was agreed.
- Put links on everything.
- Keep the length a 5-minute read.
- Keep it in the explainers folder until the user asks to publish it, then move it next to the related work.

---

## Visual form chooser

| Shape of the information | Use | Fallback |
|---|---|---|
| Events in time | `Kit.timeline` | timestamped list |
| Causal chain / request path | `Kit.flow`, broken hop `hi` | numbered "because" chain |
| Architecture | `Kit.flow` at one zoom level, labelled arrows | indented component list |
| Steps / plan | `Kit.steps` | numbered checklist |
| Part-whole of money | `Kit.waterfall` + `Kit.ledger` | table with total row |
| Options compared | `Kit.options` + `Kit.matrix` | 2×2 |
| Deviation from normal | `Kit.line` with `band` + `events` | KPI with delta |
| Same metric across segments | small-multiple `Kit.line`s, same y | sorted `Kit.bars` |
| Ranking / contributors | `Kit.bars`, sorted, highlight one | table |
| Many items' status | `Kit.status` | exceptions-only list |
| Before vs after | `Kit.beforeAfter` | diff table |
| Decide per item, or one yes/no | `Kit.review` | numbered questions in the page |
| One number that matters | `Kit.kpis` (value + unit + comparison) | sentence |
| Terms the reader may not know | `<dfn data-term>` + `Kit.glossary` | inline parenthetical |

Encoding rule: quantities go on position or length. Colour is for category or state (always with an icon and a label), never for magnitude. No 3D, no pies, no gauges, no dual axes.

## Text rules

- **Headings are claims.** The H1, section headings and chart captions all state the "so what". "Invoice doubled because…", not "Invoice analysis".
- **Lengths:**
  - H1: 15 words at most
  - section heading: 10 words
  - paragraph: 3 sentences / 60 words
  - table cell: 8 words
  - chart annotation: 8 words
  - "what now" list: 3 items
  - compared options: 5
- **Numbers carry a unit, a comparison and a time scope.** "1,755/day, -18% vs 8-wk avg", never a bare "18%".
- **Label the data directly.** Annotate the one point that matters. Grey out the context.
- **Use the reader's identifiers:** real enum values, IDs, file paths, PR numbers, linked.
- **Name each thing once and keep the name.** Readers get lost when one workflow has two names.
- **Separate known from inferred** (`.badge.known` / `.badge.inferred` / `.badge.hypothesis`).
- **Define every term the reader might not know**, inline with `<dfn data-term>`. An undefined term is the most common reason a reader stops.

## Interaction rules

- **Zero clicks.** The page makes its full point without any. `<details>` holds evidence only, never something the reader needs, and nests at most 2 levels.
- **Interactions that are allowed:**
  - hover tooltips on dense chart marks
  - a "differences only" toggle
  - click-to-copy on IDs and commands
  - sticky headers
- **A read-only page that waits for the window to close ends with `Kit.reply`**, so the reader can send a question or follow-up back. Leave it off display tabs (`EXPLAINER_DISPLAY=1`): they return right after load and nothing receives the reply. A `{action:"reply", comment}` result means: read `comment` and act on it.
- **Sliders and toggles** only for a genuine "what if?" (a threshold, a price, a date range), set to the recommended value by default.
- **No decorative animation**, no scroll effects, no entrance transitions.
