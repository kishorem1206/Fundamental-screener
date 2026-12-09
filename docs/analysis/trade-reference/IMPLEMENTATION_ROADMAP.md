# Implementation roadmap (for approval; nothing built yet)

**Phases** are small, can each be used on their own, and are ordered by value per risk. Each needs your approval before it starts.

**Applies to every phase:**
- **No LLM calls.** All of this is computation over data we already hold, so scheduled jobs stay free.
- **Methods:** no changes to existing calculations. New figures appear beside the old ones with a basis label.
- **Charting:** no new charting library.
- **Timeframes:** 5 minutes stays the minimum.
- **Recommendations:** none; nothing here is a call or a recommendation.

**Checks, every phase:**
1. Unit tests against hand-worked values.
2. A gold-set check on 3 stocks (TCS, HDFCBANK, RELIANCE) for each new figure.
3. The full pytest suite, run *without* bench settings.
4. `npx tsc --noEmit` and both builds.
5. A bench browser check with screenshots.

Abbreviations: **FA** = `frontend/src/pages/full-analysis`, **CH** = `frontend/src/pages/technical/chart`, **B** = `backend/app`.

---

### R0. A shared metric-row component and number type
| Field | Detail |
|---|---|
| Page/module | design system: Full Analysis Scores, Peers, Sector; the chart panels |
| Reference | [03:58], [04:02] (ratio rows: formula under the name, median, P25–P75, sparkline) |
| Existing state | values are rendered by each tab in its own way; no mono token |
| Gap | no single component for value + formula + peer context + trend + hover series + source |
| Proposed change | `MetricRow` and `RangeBar` components; a `--font-mono` token; tabular numerals; honesty chips |
| Files affected | `frontend/src/index.css`, new `frontend/src/components/metrics/MetricRow.tsx` and `RangeBar.tsx`; adopted in `FA/tabs/ScoresSection.tsx` and `FA/tabs/PeerSection.tsx` |
| Backend changes | none |
| Frontend changes | the components, plus adoption in 2 tabs |
| Dependencies | none |
| Tests | a component render test; screenshots of both tabs in both themes; no value changes (diff of rendered numbers before and after) |
| Complexity / Priority | Low / **High** |

### R1. Research panel in the chart workspace: Snapshot
| Field | Detail |
|---|---|
| Page/module | Chart workspace, right strip |
| Reference | [03:26] Snapshot; [04:15] "worth knowing now" |
| Existing state | `DetailsPanel` (price, key stats, EPS, performance); `glance.py` across-the-app reading |
| Gap | no compact research snapshot beside the chart: no tile grid, no scorecard with checks, no 52-week range bar, no "now" box |
| Proposed change | a new "Research" side panel with sub-tab pills; the Snapshot tab shows tiles, the 52-week range, the across-the-app scorecard (n/N where a method has checks), price vs Nifty, and "Worth knowing now" (next results, pending corporate action, filings in the last 7 days, SEBI match) |
| Files affected | new `CH/panels/ResearchPanel.tsx`; `CH/layout/ChartCell.tsx` (`SideId`); `CH/shell/RightStrip` (icon); `B/glance.py` (expose check lists where they exist); new `B/routes/technical/chart_research.py` (`/api/chart/research/{symbol}/snapshot`), reading existing stores only |
| Backend changes | one read-only aggregate endpoint, cached in Redis (`fa:` prefix, 10 minutes) |
| Frontend changes | the panel shell (resizable, wider button) and Snapshot |
| Dependencies | R0 |
| Tests | endpoint values equal Full Analysis for 3 stocks; panel e2e case (open, switch stock, values change) |
| Complexity / Priority | Medium / **High** |

### R2. Research panel: Business, Quality, Financials, Events (existing content)
| Field | Detail |
|---|---|
| Page/module | Chart Research panel |
| Reference | [03:53], [03:58] pillars and Piotroski, [04:05], [04:15] |
| Existing state | all content exists in Full Analysis (`ResearchCards.tsx`, ScoresSection, `FinancialsScreen`, News/Calendar) |
| Gap | not reachable from the chart |
| Proposed change | tabs reuse the existing components (`ResearchCards` gets a "panel" variant); segment 3-way share bars (revenue/PBIT/assets, from `business_segments`); per-metric threshold hovers on framework pillars |
| Files affected | `FA/research/ResearchCards.tsx` (variant), `CH/panels/ResearchPanel.tsx`, `FA/tabs/ScoresSection.tsx` (hover data); `B/routes/analysis/segments.py` (shares, if not already returned) |
| Backend changes | none or minimal (segment shares) |
| Frontend changes | four tabs |
| Dependencies | R1 |
| Tests | same values in panel and tab; e2e per tab |
| Complexity / Priority | Medium / **High** |

### R3. Peer quartiles and rank
| Field | Detail |
|---|---|
| Page/module | Peers tab, Ratios (panel) |
| Reference | [03:58] industry median, P25–P75, "n comparable", leader and rank |
| Existing state | sector medians only (`FA/tabs/PeerSection.tsx:128`); `B/fundamental/framework/sector_rank.py` |
| Gap | no quartiles, no n, no matched-basis count, no "leader · rank n of N" |
| Proposed change | quartiles per ratio over basic-industry peers with the same fiscal-year end and consolidation basis; winsorized P5/P95 for medians; n printed; "too few peers" when n < 8 |
| Files affected | new `B/fundamental/framework/peer_stats.py`; `B/routes/analysis/fundamental.py` (peers payload); `FA/tabs/PeerSection.tsx`; MetricRow (R0) |
| Backend changes | new calculation over `fa_bulk_metrics`; cached per industry for 24 hours |
| Frontend changes | quartile band in rows; rank line |
| Dependencies | R0 |
| Tests | quartiles vs a numpy hand calc on one industry; consolidated-first rule respected; gold check on TCS IT peers |
| Performance | one query per industry (about 200 industries), well under 1 s each, cached |
| Complexity / Priority | Medium / **High** |

### R4. Valuation additions: reverse DCF, normalized-profit bridge, valuation-range strip
| Field | Detail |
|---|---|
| Page/module | Scores tab, Research ▸ Valuation |
| Reference | [03:58] valuation models; [04:20] §21–22 |
| Existing state | DCF (Deep Report), EPV and historical-multiple fair values (`B/reporting/research_more.py:251`), sensitivity grid; `core_ttm` one-off quarter |
| Gap | no implied growth; no other-income normalization; methods are not shown on one strip |
| Proposed change | A1 reverse DCF (bisection on the existing DCF inputs); A2 bridge (one-off other income > 1.5× the 5-year median, after tax) as a **labelled** normalized P/E beside the reported one; A4 range strip |
| Files affected | `B/fundamental/bie/valuation.py` (expose the inputs), new `B/fundamental/calculations/reverse_dcf.py` and `normalized_profit.py`; `B/routes/analysis/valuation.py`; `FA/tabs/ScoresSection.tsx`; `RangeBar` (R0) |
| Backend changes | two pure functions plus payload fields |
| Frontend changes | strip, bridge table, implied-vs-delivered line |
| Dependencies | R0 |
| Tests | reverse DCF round-trip (solve then recompute gives the price within ₹0.5); bridge hand calc; no change to existing fair values (snapshot test) |
| Complexity / Priority | Medium / **High** |

### R5. Moat evidence, ROIIC, capex/depreciation, earnings-quality gap, margin position
| Field | Detail |
|---|---|
| Page/module | Overview (moat), Quality and Cash Flow tabs, Research ▸ Business and Quality |
| Reference | [03:53] moat and cycle position; [04:20] §14, §23 |
| Existing state | inputs all held (Screener history, `fa_bulk_metrics`, peers); `research_more.cycle` |
| Gap | no moat card, ROIIC, capex/dep or margin-percentile; H1 is new |
| Proposed change | B3 moat card (7 tests, Screener ROCE, basic-industry peers, **no score impact**); B1 ROIIC (n/m guard); B2 capex/dep and CWIP/net block; H1 the 5-year (PAT − CFO)/PAT gap; H2 OPM position in its 12-year range with the 2-quarter direction |
| Files affected | new `B/fundamental/calculations/moat.py` and `capital_returns.py`; `B/reporting/research_more.py` (cycle position); `FA/research/ResearchCards.tsx`; `FA/tabs/CashFlowIntelligenceSection.tsx` |
| Backend changes | pure functions over stored series |
| Frontend changes | moat card, three metric rows |
| Dependencies | R0, R3 (industry median OPM) |
| Tests | each against hand values for TCS and one cyclical (TATASTEEL); lenders excluded |
| Complexity / Priority | Medium / High |

### R6. Own-history P/E and P/B bands with Z-score
| Field | Detail |
|---|---|
| Page/module | Scores ▸ valuation, Research ▸ Valuation; optionally a chart indicator |
| Reference | [04:24] weekly P/E bands (prior 156 weeks only) |
| Existing state | `B/fundamental/calculations/historical_valuation.py` (percentile vs median, ±15%); `valuation_history`; prices from 2006 |
| Gap | no weekly series or σ bands; the stored P/B band uses today's face value (known flaw) |
| Proposed change | a weekly P/E and P/B series (adjusted close ÷ EPS and BVPS legally public by that week, BVPS = net worth ÷ (PAT ÷ EPS)); trailing-only mean and σ; Z; n shown |
| Files affected | new `B/fundamental/calculations/valuation_bands.py`; `B/routes/analysis/valuation.py`; `FA/tabs/ScoresSection.tsx` (band chart with Lightweight Charts, already in the app) |
| Backend changes | computed on request, cached per stock (24 hours) |
| Frontend changes | band chart and Z chip |
| Dependencies | R0 |
| Tests | trailing-only (no look-ahead) unit test; Z hand calc; TCS P/E band vs the reference's mean 24.85 / σ 5.79 as a sanity check (not a gold value) |
| Complexity / Priority | Medium / Medium |

### R7. Results: the stock's typical move
| Field | Detail |
|---|---|
| Page/module | Research ▸ Events, Full Analysis Calendar |
| Reference | [04:15] reaction definition and "typical move" |
| Existing state | `results_calendar`, NSE results filings, prices 2006+, `market_index_daily` |
| Gap | no event study |
| Proposed change | D1: per past result, the abnormal reaction vs Nifty (first close after release time minus last close before); median absolute move, up/down count, last 12 events |
| Files affected | new `B/fundamental/results/reaction.py`; `B/routes/analysis/fundamental.py` or a new route; `FA/tabs/CalendarSection.tsx`; Research panel Events |
| Backend changes | per-stock calculation, cached until the next result |
| Frontend changes | small table and chip |
| Dependencies | R1 (for the panel) |
| Tests | release-time handling (pre-market vs after-hours) on 3 known dates; Nifty subtraction hand calc |
| Complexity / Priority | Low / Medium |

### R8. Watchlist groups: portfolio and index constituents
| Field | Detail |
|---|---|
| Page/module | Chart Watchlist panel |
| Reference | [04:29] |
| Existing state | user lists (`chart_watchlists`, `CH/panels/MarketPanels.tsx:25`); `index_constituents` and `nifty_indices`; read-only `pf_holdings` |
| Gap | the groups aren't selectable as lists |
| Proposed change | group selector: My lists · Portfolio (read-only) · Indices · each index's constituents; last price with date; the selected pane is outlined, and a click loads into it |
| Files affected | `CH/panels/MarketPanels.tsx`; `B/routes/technical/nifty_index.py` (reuse); a portfolio read route (existing) |
| Backend changes | none or minimal |
| Frontend changes | selector and virtualised rows (up to 752) |
| Dependencies | none |
| Tests | Nifty 50 count = 50; holdings are read-only (no write calls in the network log) |
| Complexity / Priority | Low / Medium |

### R9. Plan panel wired to the position drawing
| Field | Detail |
|---|---|
| Page/module | Chart workspace |
| Reference | [04:40], [04:46] |
| Existing state | D7 positions: account, risk % or amount, lots, quantity, theoretical P&L (`CH/drawings/forecast.ts`) |
| Gap | no form; no checks; no saved plan |
| Proposed change | Plan panel: capital, risk chips, entry and stop (from chart), quantity, value, risk; checks (stop distance, fits capital, share of capital, Stage/trend not against it, results within 21 days); saved as a note on the chart (`chart_notes`) |
| Files affected | new `CH/panels/PlanPanel.tsx`; `CH/drawings/useDrawings.ts` (two-way sync); `B/technical/chart/store.py` (note kind) |
| Backend changes | reuse `chart_notes` (no new table) |
| Frontend changes | panel |
| Dependencies | none (D7 done) |
| Tests | quantity = floor(capital × risk ÷ |entry − stop| ÷ lot) × lot hand cases; **no order controls** (a test asserts no Buy/Sell buttons) |
| Complexity / Priority | Low / Medium |

### R10. Your ratios (user formulas over yearly fundamentals)
| Field | Detail |
|---|---|
| Page/module | Ratios tab / Research ▸ Ratios |
| Reference | [04:02] |
| Existing state | price-series expression language, checked on the server (`B/technical/chart/script.py`, `chart_scripts`) |
| Gap | no fundamental fields |
| Proposed change | the same language with a field table (revenue, ebitda, pat, cfo, capex, debt, equity, assets, shares, dividends, dep, interest, other_income; FY series), saved per user and shown on every stock |
| Files affected | `B/technical/chart/script.py` (field context), new `B/routes/analysis/user_ratios.py`; `chart_scripts` with a `scope` column **or** reuse JSON in `chart_user_settings` (prefer the latter: no schema change) |
| Backend changes | evaluation over the annual series |
| Frontend changes | editor (reuse ScriptsTab parts) and results row |
| Dependencies | R0 |
| Tests | the checker refuses anything but arithmetic over fields; hand values for `cfo / pat` on TCS |
| Complexity / Priority | Medium / Medium |

### R11. Factor context: 12-1, residual and volatility-adjusted momentum
| Field | Detail |
|---|---|
| Page/module | Research ▸ Snapshot; Combined Score (display only) |
| Reference | [03:26] |
| Existing state | RS framework (`B/fundamental/framework/relative_strength.py`), CANSLIM RS |
| Gap | the three factors |
| Proposed change | a nightly universe rank (2,624 stocks), shown as percentiles; **not in any score** |
| Files affected | new `B/technical/factors.py`; nightly step in `B/jobs/nightly.py`; a small table, or JSON on `fw_scores.detail` (prefer JSON: no schema change) |
| Backend changes | one pass over `price_bars_daily` (about 1 s); residual needs 36-month regressions per stock (about 30 s for the whole universe) |
| Frontend changes | a strip of three percentiles |
| Dependencies | R1 |
| Tests | ranks vs a pandas reference on 20 stocks; residual on synthetic data with a known beta |
| Complexity / Priority | Medium / Low |

### R12. History: monthly score trajectory and stage strip
| Field | Detail |
|---|---|
| Page/module | Research ▸ History |
| Reference | [04:09] |
| Existing state | `fw_scores` daily rows (from when scoring began) and the `momentum.py` reconstruction (today, −6 months, −12 months); `stage_history` |
| Gap | no monthly point-in-time replay |
| Proposed change | F1: month-end replay of quality, valuation and trend using actual NSE filing dates and the share count at the time; F2: stage strip; small multiples on one crosshair |
| Files affected | new `B/fundamental/framework/replay.py`; cache table **only if needed** (first try JSON in `fw_scores.detail` of the month-end rows); `CH/panels/ResearchPanel.tsx` |
| Backend changes | heavy: 73 months × 2,624 stocks is about 190k rebuilds. Do it lazily per stock on first open (a few seconds), then month-end only, incrementally |
| Frontend changes | trajectory chart and stage strip |
| Dependencies | R1, R6 (bands use the same point-in-time EPS) |
| Tests | look-ahead test (a filing dated after m never affects m); the replay at today equals the live score within rounding |
| Complexity / Priority | **High** / Low |

### R13. Results-reaction tilt (optional)
| Field | Detail |
|---|---|
| Page/module | Research ▸ Events |
| Reference | [04:15] model and out-of-sample table |
| Existing state | R7 |
| Gap | the odds model |
| Proposed change | a logistic model on 8 pre-event features, fitted on older events and tested on the latest 12 months; shown only as odds against the base rate, with the test table always visible |
| Dependencies | R7 |
| Tests | out-of-sample table reproduced; no feature uses post-event data |
| Complexity / Priority | High / Low. Recommend deferring: the reference's own edge is small (42% vs 38%) |

---

## Recommended sequence
1. **Foundations and the biggest visible gain:** R0 → R1 → R2. Every fundamental beside the chart, with no new maths.
2. **New maths with clear value:** R3 → R4 → R5.
3. **Smaller standalone features:** R8, R9 and R7, in any order.
4. **Deeper calculations:** R6 → R10.
5. **Later, if wanted:** R11 → R12 → R13.

**Not planned** (see `ADDITIONAL_METRICS_AND_ENHANCEMENTS.md` §I):
- phase codes, mechanical forecasts, quarterly P/E;
- generic industry text;
- Sharia without a cited rule set;
- smallcases, community, PWA;
- 8 panes and named drawing sets (both low value; could join the drawing phases D10–D14 if you want them).

## Coverage: each reference save and its phase
| Save | Phases |
|---|---|
| 03:26 Snapshot | R0, R1, R11 |
| 03:53 Business | R2, R5 |
| 03:58 Fundamentals | R0, R3, R4, R5 |
| 04:02 Ratios | R0, R3, R10 |
| 04:05 Financials | R2 (existing content) |
| 04:09 Trajectory | R12 |
| 04:15 Events | R1, R7, R13 |
| 04:20 Research | R4, R5 (link to our Editorial/Deep Report) |
| 04:24 Multibagger | R6 |
| 04:29 Watchlists | R8 |
| 04:35 Options & OI | none (ours already covers it) |
| 04:40 / 04:46 Plan trade, Script editor | R9, R10 |
