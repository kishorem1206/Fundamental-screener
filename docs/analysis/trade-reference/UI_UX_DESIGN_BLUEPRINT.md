# UI/UX design blueprint

**Goal:** a research terminal, not a dashboard of cards. It should be dense, quiet and exact, and every number should explain itself on demand.

**Starting point:** our existing tokens in `frontend/src/index.css`, in both themes:
- `--bg-base`, `--bg-card`, `--bg-card-hover`, `--bg-input`;
- `--text-primary`, `--text-secondary`, `--text-muted`, `--text-dim`;
- `--border-subtle`, `--border-accent`;
- the accent-gold family;
- `--font-display` (Fraunces) and `--font-body` (Inter);
- the `.eyebrow` and `.stage-pill` classes.

**The reference's tokens** are in `REFERENCE_PAGE_INVENTORY.md` §3. We borrow its *structure*, not its purple palette.

## 1. Design system rules (additions to what we have)

| Rule | Spec | Reason (reference) |
|---|---|---|
| **Numbers in a monospace face** | add `--font-mono: "JetBrains Mono", ui-monospace` for values, prices and table figures, with tabular numerals (`font-variant-numeric: tabular-nums`) | the reference's mono values keep columns aligned [03:26] |
| **Two text sizes for data** | labels 11 px uppercase eyebrow (letter-spacing 0.12em, `--text-dim`); values 14 px mono (`--text-primary`); section titles 16–18 px Fraunces; no headings above 20 px inside the workspace | the reference keeps headings small and data dense |
| **Colour means something** | green and red only for direction or state; amber for "provisional / watch / low confidence"; the gold accent only for selection and focus; grey for "not rated" | the reference reserves colour [03:58] |
| **Every metric has three layers** | (1) value; (2) one-line formula or definition under the name (`--text-dim`, 11 px); (3) hover: the yearly series, source, retrieval date and basis (consolidated/standalone, TTM/FY) | the reference puts the formula under the name, with years in the tooltip [03:58] |
| **Peer context inline** | `27.0% · median 18% · P25–P75 8–20% · n 45`, with a thin bar marking the stock's position inside P25–P75 | reference [03:58]; our C1 |
| **Trend inline** | a 60 × 16 px sparkline with a change label ("↑ 1 pp, change, not a rating") | reference [03:26] |
| **Honesty chips** | small chips: "Reported · not rated", "Provisional", "Coarse (n = 4)", "Consensus (third-party)", "Theoretical" | the reference's devices; they fit our existing labelling rules |
| **Cards only for groups** | one surface per section, hairline separators inside, no nested cards, no gradients, no shadows beyond the existing one | avoid the excess-card look |
| **Tables** | 28 px rows; right-aligned mono numbers; a sticky first column; a header hover for formula; conditional formatting limited to a 10% tint of green/red on cells outside P25–P75 or crossing a threshold | the peer table at [03:58] |
| **Range bars** | the 52-week range, valuation range and P25–P75 all share one component: a track, a band and a marker | the reference uses three different ones |
| **Checklists** | the n/N progress bar plus a row of tick squares; the hover names each check; "Blocked by:" lists the failed checks | screener scorecard [03:26] |
| **Units always visible** | ₹ cr in Indian grouping (`toLocaleString("en-IN")`), %, pp, x and days, written next to the header, not repeated in every cell | reference [04:05] |
| **Every block has a source footer** | "Source · as of · basis", one line, `--text-dim` | reference, every block |
| **Limits box** | each section can end with "What these sources can't tell you" (collapsed) | reference [03:53], [04:20] |

## 2. The chart workspace side panel ("Research" panel)
- **Placement:** this is the main UI opportunity. Our chart has stock *screens* and a right *strip* of panels, but the fundamentals are spread over Full Analysis's 20 tabs.
- **Add one Research panel** to the right strip, resizable (it already scrolls), with sub-tabs in a wrapping pill row:

```
Research · TCS                                    [⤢ wider]
(Snapshot)(Business)(Quality)(Valuation)(Ratios)(Financials)(History)(Events)(Report ↗)
```

- **Snapshot:**
  - a 2-column tile grid: market cap, P/E (reported), P/E (normalized, labelled), P/B, EV/EBITDA, ROE (basis), ROCE (Screener), D/E, dividend yield, promoter %;
  - the 52-week range bar;
  - the **Across the app** scorecard (from `glance.py`): one row per method, with state chip, n/N and "open";
  - **Factor context** (E1–E3);
  - price vs Nifty (1M–3Y);
  - "Worth knowing now" (D3).
- **Business:** reuse `ResearchCards.tsx` (variant "panel"), in the order identity → segments (3-way share bars) → growth mix → cycle (with H2) → value chain → moat evidence (B3) → management and board → limits box.
- **Quality:** framework pillars with per-metric thresholds in the hover; Piotroski with each test; Sloan; earnings-quality gap (H1); ROIIC (B1).
- **Valuation:**
  - the valuation-range strip (A4);
  - DCF with a sensitivity grid;
  - reverse DCF (A2 bridge, A1);
  - own-history P/E and P/B bands with Z (A3);
  - vs peers.
- **Ratios:** first-level and supporting ratio rows (§1 three layers, C1 peer context); **Your ratios** (G1) at the end.
- **Financials:** the existing `FinancialsScreen` (annual/quarterly), plus the CAGR table.
- **History:** monthly trajectory (F1), with the stage strip (F2) under it, and small multiples (P/E, ROE, ROCE, P/B) that share one time axis and one crosshair.
- **Events:** calendar, filings, news, the typical results move (D1).
- **Report ↗:** opens the Editorial Report or Deep Report, not a copy of them.

**Rule:** the panel **reads** the same endpoints as Full Analysis. There is no second computation path.

## 3. Full Analysis tabs
- **Keep the 20 tabs.** Add the same metric-row component (§1) to Scores, Peers and Sector, so the two places read identically.
- **Add two blocks:**
  - "Moat evidence" in Overview;
  - "Valuation range" at the top of Scores.

## 4. Plan panel (trading)
- **Form layout:** capital, risk % (0.5/1/2 chips plus custom), entry (with "from chart"), stop (with "from chart", ATR or swing low); outputs quantity, value and risk. Wired both ways to the D7 position drawing.
- **Checks list:**
  - stop distance;
  - fits the capital;
  - share of capital;
  - "the chart does not argue against it" (Stage and trend);
  - next results within 21 days (`results_calendar`).
- **Footer:** "A plan, not advice". **No order buttons**, and no Buy/Sell verbs as controls; the quantity is labelled "Quantity", not "Buy".

## 5. Watchlist panel
- **Group selector:** My lists · Portfolio (read-only holdings) · Indices · Index constituents (Nifty 50, Next 50, Midcap 150, …).
- **Rows:** symbol, last price with its date, and change, with sorting and filtering. A click loads the symbol into the selected pane; the selected pane is outlined.

## 6. Interaction rules
- **Hover reveals; click navigates.** Every number has a hover. Every method chip opens its screener or tab.
- **Keyboard:** `[`/`]` switches panel tabs and `W` widens the panel. These are additions to the existing shortcuts.
- **Empty states** say why, and what would fill them (the reference's pattern: "No peer data", "Strike-level data appears once…").
- **Loading:** skeleton rows at the final layout size, never layout jumps.

## 7. Responsive
- **Under 1,280 px,** the side panel overlays the chart, with its width remembered.
- **Under 900 px,** the panel becomes a full-screen sheet.
- **Tables** keep a sticky first column and scroll horizontally, with a "scroll →" hint, as the reference does.

## 8. What not to copy
- The purple accent: ours is gold.
- Four different ROE values, and quarterly P/E figures.
- Phase codes without documented rules.
- A drawing toolbar on every small multiple (the reference's macro charts repeat the full toolbar four times [04:09]). Use one shared crosshair instead.

## 9. Coverage: the design source for each save
| Save | Design lessons taken | Where it lands |
|---|---|---|
| 03:26 | tile grid, range bar, checklist cards, sparkline with change label | §1, §2 Snapshot |
| 03:53 | segment share bars, source sentences, limits box | §1, §2 Business |
| 03:58 | ratio row (formula, median, P25–P75, n, trend), pillar thresholds in the hover | §1, §2 Quality and Ratios |
| 04:02 | "Your ratios" editor placement | §2 Ratios |
| 04:05 | units stated once, horizontal-scroll statement with a sticky first column | §1, §7 |
| 04:09 | small multiples (but one shared crosshair, not four toolbars) | §2 History, §8 |
| 04:15 | "now" box and empty states that explain themselves | §2 Snapshot and Events, §6 |
| 04:20 | section navigator; "Not included" with reasons | §2 Report ↗, §1 limits box |
| 04:24 | band chart with a series toggle, "why this matched" list | §2 Valuation |
| 04:29 | group selector; click loads the selected pane | §5 |
| 04:35 | empty state explaining what fills it | §6 |
| 04:40 | plan form, checks list, "a plan, not advice" | §4 |
| 04:46 | editor overlay over the chart | §2 Ratios (Your ratios) |
