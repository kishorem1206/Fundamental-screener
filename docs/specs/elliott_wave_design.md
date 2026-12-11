# Elliott Wave + Fibonacci engine: design

Code: `backend/app/technical/elliott/`. Plan: phases E1–E6 (approved 11 Dec 2026). This file covers the engine (E1).
Every number lives in `settings.py`, tagged with its source.

The engine answers three questions for every stock and timeframe (1M, 1W, 1D, 4H, 1H):
- **Where is the wave?** It gives a primary count, up to 2 alternates that really differ, and up to 3 rejected near misses, each with the rule it broke.
- **Where could the next wave go?** It gives a Fibonacci zone where independent relationships meet, plus the first projection.
- **Where does the count become invalid?** It gives a price, with the rule behind it, and the distance in % and ATR.

The engine is for research display only. It feeds no score, gate, Combined score, Stage or Decision. It makes no LLM calls, writes nothing and stores no new market data. Every reading carries the disclaimer "One reading of the swings, not a fact … reference levels, not targets or stops." A test fails on any buy, sell, entry, stop-loss or target-price wording.

## Sources
| Tag | Source | Used for |
|---|---|---|
| EWF | elliottwave-forecast.com, "Elliott Wave Theory" (read 10 Dec 2026) | Fibonacci tables per wave, the three impulse rules, the extension guideline |
| EWF-M | elliottwave-forecast.com, "Elliott wave analysis mistakes" (read 10 Dec 2026) | the safeguards: simplest pattern first, several counts, rules never bent, higher timeframe for direction, capped confirmation, invalidation always shown |
| F&P | Frost & Prechter, the standard canon | subdivisions, diagonals as the only overlap exception, channels, alternation, EWO = SMA5 − SMA35 of (H+L)/2 |
| HOUSE | chosen while looking at the reference charts | swing thresholds, zone widths, status distances, score weights |

Investopedia's two pages refuse automated fetches, so the standard F&P rules they describe are used instead.
EWF's "3-7-11 swings" and "Blue Box" are the vendor's paid methods: they are not explained on the pages and are not copied.

HOUSE numbers are **validated against the reference set, not fitted to it**. No number is tuned to forward returns. The historical check (E6) is reported, never used to set a rule.

## Pipeline (`engine.analyse_arrays`)
1. **Swings** (`swings.py`). A causal zigzag on completed candles, with a threshold of max(k × ATR14, % floor). The ATR used is never below half its median over the last 50 candles, so a quiet stretch creates no micro-swings. A pivot confirms once price reverses by the threshold. A rising candle checks its low first. The candle that set the extreme can't reverse. A pivot closer than the minimum bars to the last one counts only if the move is ≥ 2× the threshold or passes the previous pivot. Every pivot but the last is confirmed. The last is the running leg's extreme, provisional (`known=None`), so a stored count never redraws. There are two degrees, minor and intermediate.

   | TF | k minor | k intermediate | % floor | min bars | min history |
   |---|---|---|---|---|---|
   | 1M | 1.5 | 3 | 8 | 2 | 36 |
   | 1W | 2 | 4 | 5 | 2 | 52 |
   | 1D | 2.5 | 5 | 3 | 3 | 120 |
   | 4H | 2.5 | 5 | 1.5 | 3 | 150 |
   | 1H | 3 | 6 | 1 | 3 | 200 |

   Fewer than 4 confirmed swings, or too little history, gives `INSUFFICIENT_DATA`.

2. **Candidate counts** (`counts.py`). Every count ends at the latest point and starts at one of the last 10 confirmed pivots of each degree. The number of legs fixes the template:

   | Legs | Impulse setup | Correction setup |
   |---|---|---|
   | 2 | W2 forming | B forming |
   | 3 | W3 developing | C developing |
   | 4 | W4 forming | ABC complete, new leg starting |
   | 5 | W5 developing | |
   | 6 | Impulse complete, correction starting | |

3. **Hard rules** (`rules.py`, on wicks). A broken rule always drops the count. A rule is never scored and never bent.
   - W2 stays inside the start of W1.
   - W3 goes beyond W1's end, checked once W3 is complete.
   - W4 stays out of W1's territory. The only exception is a contracting diagonal: W3 < W1, W4 < W2, W5 < W3.
   - W3 is not the shortest of 1, 3 and 5. While W5 runs, this becomes a **W5 cap**: W4's end + W3's length.
   - A zigzag's B stays inside the start of A.
   - A B of 90% or more of A makes a flat: 105% or less is regular, more is expanded.
   - B is no larger than 161.8% of A.

   Diagonals, running flats and truncated Cs are **rare**. They score × 0.85 and are only alternates while a common count exists.

4. **Guideline score** (0–100, the "fit"):

   | Part | Points | Measures |
   |---|---|---|
   | Fibonacci | 40 | ratio fit of every completed wave: full within ±0.03 of an ideal, 0.5 at the band edge, 0 outside; for W5 and C, the best of their relationships |
   | Proportion | 10 | each finished correction lasts 0.25–4× the wave before it |
   | Alternation | 10 | W2 against W4: depth (sharp or sideways) and time |
   | Extension | 10 | one of W1, W3, W5 extended (≥ 1.382× the next longest); W1 ≈ W5 when W3 is extended |
   | Momentum | 15 | EWO: W3 stronger than W1, near zero at W4's end, W5 weaker than W3 (divergence); C weaker than A |
   | Volume | 5 | W2 lighter than W1 and W3, W5 lighter than W3; B lighter than A |
   | Channel | 5 | W4 near the 2–4 line's parallel through W3, W5 near the parallel through 3 |
   | Context | 5 | the anchor is the extreme of the span before it; on the intermediate degree, impulsive waves do not subdivide into 3 minor swings |

   A part with no evidence yet earns half its points.

   **The running leg's momentum** is compared only once the leg has passed the end of the leg it is measured against. A leg still short of that point has not had its strongest stretch, so it would always look weaker. Before this rule, "C" beat "wave 3" on the same swings almost every time, by exactly the 15 momentum points.

5. **Choice** (`engine._choose`).
   - **Primary:** the best common count, by rounded fit, then agreement with the higher timeframe's context, then more legs, then the later anchor.
   - **Alternates:** at most 2, each scoring at least 50% of the primary. Each must differ in setup or direction, or have a different pattern with an invalidation more than 1 ATR away.
   - **Close call:** flagged when an alternate is within 10 points. It is marked separately when the close alternate points the other way.

6. **Fibonacci zone** (`fib.py`).
   - **Relationships:** each setup's are worked out from its own waves. On top come the last 40 swing highs and lows and the higher timeframes' levels.

     | Setup | Relationships |
     |---|---|
     | W2 | 50 / 61.8 / 76.4 / 85.4% of W1 |
     | W3 | 161.8 / 200 / 261.8 / 323.6% of W1 from W2's end |
     | W4 | 14.6 / 23.6 / 38.2 / 50% of W3, and the prior minor fourth wave |
     | W5 | W5 = W1; 61.8% of 0→3 from W4's end; inverse 123.6 / 161.8% of W4 |
     | After W5 | 38.2 / 50 / 61.8% of 0→5 |
     | B | 50–85.4% of A |
     | C | 61.8 / 100 / 123.6 / 161.8% of A from B's end; flats also against B |
     | Corrections | 38.2 / 50 / 61.8% of the wave before them |

   - **Clustering:** levels within 2 × max(0.5 ATR, 0.75% of price), capped at 2% of price, form a group.
   - **Zone:** a group becomes a zone only with a level of the setup's own and **at least two independent base families**. All swing levels together count as one family; each higher timeframe counts as one. Two ratios of the same wave are never confluence.
   - **Choosing a zone:** groups behind the running leg's start are skipped. Zones still ahead of price win, then strength (higher-timeframe levels weigh 1.5), then nearness.
   - **Fallback:** with no zone, the setup's core band is used, marked "single relationship".
   - **First projection:** the nearest relationship still ahead.
   - **Structure reference:** the nearest swing level beyond the projection.

7. **Invalidation** (`fib.invalidation`):

   | Setup | Invalid beyond | Also |
   |---|---|---|
   | W2 | the start of W1 | |
   | W3 | the end of W2 | hard: the start of W1 |
   | W4 | the end of W1 | |
   | W5 | the end of W4 | the W5 cap when W3 < W1 |
   | Impulse complete | a new extreme beyond W5 | |
   | B | the start of A | |
   | C | the end of B | |
   | ABC complete | a new extreme beyond C | |

8. **Status** (`status.py`), from the last completed candle. A live price is shown apart.

   | Status | When |
   |---|---|
   | Turning | the leg's extreme reached the zone (within tolerance), price has come back ≥ 1 ATR, and the close is outside the zone |
   | Testing | the candle overlaps the zone |
   | Approaching | within 2 ATR or 3% of the zone's near edge |
   | Forming | further away, moving towards it |
   | Past zone | price has gone through the zone |
   | Invalidated | set by the scan (E2) when price crosses a stored count's invalidation; suppressed across a split or bonus ex-date |

   `completed_in_zone` records whether the previous wave (W2 for a W3 count, B for C, and so on) ended inside its own zone.

9. **Multi-timeframe.** Each count has an *implication*, the next expected move, and a *context*, the larger trend. `inspect.read_stock` runs 1M → 1H and passes each timeframe's levels and context to the next one down. The agreement score is E2.

## The chart
- `charts_more.elliott()` now calls the engine (with a 60-candle minimum). It draws the first impulse count (primary or alternate) at W5 or later, with its invalidation level.
- The chart's own Zig Zag study (`studies_more._zigzag`) is **not** replaced. It is a percentage zigzag the user sets by hand; the engine's ATR zigzag has different inputs. This is a deviation from the plan, which proposed one shared core.
- A new study, "Elliott wave oscillator" (`ewo`, SMA5 − SMA35 of the median price, a zero line), sits next to the Awesome Oscillator and uses `momentum.ewo`.

## Checking a reading
```bash
cd backend
uv run python -m app.technical.elliott.inspect PETRONET               # every timeframe
uv run python -m app.technical.elliott.inspect SBIN --tf 4H --as-of 2026-12-10
uv run python -m app.technical.elliott.inspect --time 120             # timing and setup counts on a random sample
```
Timing (11 Dec 2026): 37 ms a stock for all five timeframes, so about 97 s for 2,624 stocks in one process. The E2 budget is 3 minutes.

## Reference set
Candidates, as of 10 Dec 2026, pinned in `tests/technical/test_elliott_reference.py` as ratios once each count is confirmed by eye:

| Stock | TF | Engine's primary (fit) |
|---|---|---|
| PETRONET | 1W | Wave C developing, regular flat up (57, close call) |
| RELIANCE | 1D | ABC complete, new leg starting, zigzag down (76) |
| HDFCBANK | 1W | Wave C developing, regular flat up (70) |
| ITC | 1M | Wave 2 forming, impulse up (52, close call) |
| SBIN | 4H | Wave 5 developing, impulse up, 4 of 4 rules (80) |

## E1 review decisions (user, 11 Dec 2026)
- **Near projection:** a wave still developing (W3, W5, C) whose candle reaches its zone reads `NEAR_PROJECTION`, never "near target".
- **Direction:** both directions are scanned and shown, with a direction filter. The Opportunity lists (E5) take rising structures only.
- **Triangles and double threes** are deferred until after E6 (built as E7, below).
- **Reference stocks:** the five below are confirmed and pinned in `tests/technical/test_elliott_reference.py`.
- **Migrations:** two. `0086` (scan, E2) and `0087` (history check, E6).

## E2: scan, storage, API
**Tables** (migration 0086). Neither table is read by any score, gate or decision; an isolation test checks this.
- **`elliott_scan`** has one row per stock and timeframe:
  - the count: status, setup, pattern, direction, state, implication, context, running leg;
  - the zone and levels: zone, projection, invalidation (and structure invalidation), distances;
  - scoring: fit, agreement share, total and `parts`;
  - close call and first alternate;
  - `invalidated` (the count that broke, while shown) and `history` (count changes, newest first, at most 10);
  - `reading`, the engine's output without the disclaimer: about 13 KB.
- **`elliott_summary`** has one row per stock: the best-ranked timeframe and each timeframe's setup, direction, state and total.

**Scan** (`elliott/scan.py`):
- **Reads:** one candle read per stock (1D over about 1,500 days). RSI and MACD direction come from `mtf_scan` in one query.
- **Order:** timeframes go from 1M down to 1H, each passing its levels and context to the next.
- **Keeping a count:** a count that still holds stays primary while it fits within 10 points of the best, so a count changes on a broken rule or a clearly better fit (engine `prev`, `kept`).
- **Invalidation:** before a row is replaced, the candles completed since it was stored are checked against its invalidation and the W5 cap, on wicks.
  - A count that broke shows as `INVALIDATED` for 5 candles, beside the new count.
  - Every change goes into `history` with its reason: broken rule, count ran its course, clearly better fit, or no count left.
  - The check is skipped when the stored points no longer sit on the candles' highs or lows (a split or bonus re-adjusted the history).
- **`--live`:** recomputes the due timeframes plus the one above each, because that timeframe's lower-timeframe turn reads them. The rest come from storage. Its state file is `cache/elliott_scan_state.json`.
- **Before migration:** the scan exits with a note while the table is missing, so the scheduled steps are harmless until 0086 reaches production.
- **Schedule:**
  - `daily.sh` and `nightly._PRICE_CHAIN`, right after `mtf.scan`;
  - `live.RECALCULATE`, as `elliott.scan --live`.

**Agreement and ranking** (`elliott/mtf.py`):
- **Agreement** is the weighted share of the three timeframes above whose context matches the count's implication: 0.5, 0.3 and 0.2, nearest first.
- **Ranking parts:**

  | Part | Points | How it is earned |
  |---|---|---|
  | Structure | 30 | the count's fit; −5 when a close alternate points the other way |
  | Confluence | 25 | 1 / 2 / 3 / 4+ independent bases give 6 / 14 / 20 / 25; +3 for a higher-timeframe level; up to −8 for a zone wider than 2 ATR |
  | Confirmation | 20 | EWO, RSI and MACD the implied way (10); the count's volume fit (5); the lower timeframe's turn (5) |
  | Agreement | 15 | the agreement share |
  | Room | 10 | full from 0.5 to 3 ATR to invalidation, falling to 0 at 8 ATR or when tighter |

  The total is labelled "sum of parts".

**Routes** (`/api/technical/elliott/…`):
- `matrix`: compact cells, Redis-cached on the scan stamp, gzipped;
- `stock/{sym}`: every stored timeframe with parts and history;
- `chart/{sym}?tf=`: the stored count in chart time (IST wall clock as UTC seconds), `available: false` when the timeframe was not scanned;
- `candles/{sym}?tf=&bars=`: OHLC plus EWO.

**Guards found on the bench:**
- A falling projection past zero is dropped, along with its zone.
- A zone's padding stops at its lowest level rather than reaching zero.

**Bench run** (11 Dec 2026, prices to 7 Dec):
- **Full scan:** 2,624 stocks, 1,123 of them intraday; 10,112 rows; 109 s; no failures.
- **`--live` with 1H due:** 4H and 1H for the 1,123 intraday stocks, 44 s.
- **Matrix:** 432 KB gzipped, the same as the MACD matrix (the plan estimated about 250 KB). It builds in 0.4 s and returns from cache in 0.03 s.
- **Table size:** 37 MB.
- **Setups on 1D:** C 976, W3 613, ABC complete 552, W4 78, W5 73, W2 51, impulse complete 50, B 10.
- **Close calls:** 63% of 1D readings have an alternate within 10 points, and 33% within 2. These are mostly the same three swings read both as 1-2-3 and as A-B-C, which only later price separates.

**Production** (approved 11 Dec 2026): 0086 applied. First full scan: 2,624 stocks, 1,142 intraday, 10,154 rows, 103 s, no failures.

## E3: the tab
The tab is "Elliott Wave" in Technical Screener (`TechnicalScreener.tsx`). Its files:

| File | Holds |
|---|---|
| `technical/elliottApi.ts` | types and fetchers |
| `technical/elliottView.ts` | labels, tone maps, cell decoding, the 8 views, filters, formatters, shared with E4 |
| `components/ElliottPage.tsx` | stat cards, views, the right-column filters, the table |
| `components/ElliottDetail.tsx` | the full-screen detail |
| `components/ElliottChart.tsx` | SVG candles with the count, zone, projection, invalidation line, alternates and EWO pane |

**Table.** It shows one row per stock with a count on the chosen timeframe. The columns are:
- Stock;
- Sum of parts, with the five part bars under it;
- Count, with the pattern, the first alternate and the close-call mark;
- Fibonacci zone, with its number of relationships and the status under it;
- To invalidation, in % and ATR;
- one chip per timeframe.

Price and change sit in the stock's tooltip, so all five timeframes fit at 1440 px without scrolling sideways.

**Detail.** It has:
- the timeframe strip;
- the chart;
- primary count, where it stands, where it fails, and the points;
- the rules with their numbers;
- the Fibonacci ratios and relationships, marking the zone's members;
- guideline fit and ranking parts;
- alternates, rejected counts and the change log;
- "Open in chart".

An alternate's label is left out where the primary has a point on the same candle.

**Checks:**
- `frontend/tests/ui/elliott.test.ts`.
- The bench browser check `backend/scripts/e2e_elliott.sh` (backend 3012, vite 5184), cases X1–X4: the tab and filters, the detail, light theme, and the timeframe switch. It also runs a wording check and saves screenshots in both themes.

## E4: the chart workspace
**Route.** `GET /api/technical/chart/{symbol}/elliott?tf=`, in `routes/technical/elliott.py`:
- A scanned timeframe (1M/1W/1D, and 4H/1H for the intraday universe) serves the stored reading (`source: "stored"`), so the chart and the screener show the same count.
- Any other chart timeframe (5m … 2H, 2D, 3M …) is counted on request by the same engine on that timeframe's completed candles (`source: "computed"`). Nothing is stored, and it takes under 0.1 s.

**Files** (`frontend/src/pages/technical/chart/elliott/`):

| File | Holds |
|---|---|
| `ewChart.ts` | the route's type and fetcher; `overlayLabels` (the running point marked "?", alternates in brackets, none printed over the primary's points); `FIB_FOR` and `countDrawings` (the drawings "Draw on chart" makes) |
| `ElliottPrimitive.ts` | the canvas overlay. It draws the zone band from the count's last point to the right edge, the dotted first projection, the dashed invalidation line, faint dashed alternates, then the primary with its labels. Colours are theme tokens resolved for the canvas, no hex |
| `useElliott.ts` | fetches the count again when a candle completes, and attaches the overlay while the panel is open or "Keep on chart" is ticked. Hidden in replay (the stored count uses later candles), the dividend-adjusted view, and price-built chart types, each with a note |
| `ElliottPanel.tsx` | the side panel (`SIDES` entry `elliott`). It shows the toggles, the five scanned timeframes (each switches the chart), the count, where it stands, where it fails, points, rules, Fibonacci relationships, momentum, alternates, rejected counts and count changes. It also has "Show the whole count" and "Draw on chart" |

**Draw on chart** uses `useDrawings.addDrawing` (one undo step per drawing). It places ordinary, editable drawings:
- the wave: `elliott_impulse` (points 0–5) or `elliott_correction` (0-A-B-C), with a count still forming drawn as far as its points go;
- its Fibonacci tool:

  | Setup | Fibonacci tool |
  |---|---|
  | W2 | retracement of wave 1 |
  | W3 | extension from 0, 1, 2 |
  | W4 | retracement of wave 3 |
  | W5 | extension from 0, 1, 4 |
  | Impulse complete | retracement of 0→5 |
  | B | retracement of A |
  | C | extension from 0, A, B |
  | ABC complete | retracement of 0→C |

**Opening from the screener.** "Open in chart" in the screener's detail calls `openTechnicalChart(symbol, tf, "elliott")`. TechnicalScreener then passes `initialSide` to ChartTab, so the chart opens with the panel and the overlay.

**Checks:**
- `frontend/tests/drawings/elliott.test.ts`: labels, drawings, partial rendering, overlay rendering and the toggles.
- Backend route test.
- Browser case X5: Open in chart → panel → timeframe strip → Draw on chart. The run's cleanup removes the drawings.

## E5: Opportunity lists and the stock summary
**Lists.** `opportunities/screens_elliott.py` reads the stored scan, which `build.load` loads as `st["ew"]` for 1D and 1W. Nothing is counted there. Every list uses daily counts and lists only:
- rising structures (the count's next expected move is up);
- liquid stocks (`liquid()`);
- counts that have not broken.

| Key | List | Labels |
|---|---|---|
| `ew_wave2` | wave 2 in its Fibonacci zone | In the zone / Turning from the zone / Approaching the zone |
| `ew_wave4` | wave 4 in its Fibonacci zone | same |
| `ew_wave3` | wave 3 developing, still before its zone | Early wave 3 |
| `ew_abc` | a falling ABC completing | C at its zone / C turning from its zone / ABC complete |
| `ew_fib` | a zone of 3 or more independent relationships under test | N relationships meet |

**Scoring.** The score is the tab's sum of parts. The parts carry their own names (`count_fit`, `fib_confluence`, `ew_confirmation`, `tf_agreement`, `room`), because the dashboard's part labels are shared by every list.

**Wiring:**
- `build.py`: CATEGORIES, a new group "Elliott & Fibonacci", CONSTRUCTIVE_LISTS, `stamps()` (a new Elliott scan refreshes the cached dashboard) and `load()`.
- `top.py`: FAMILY `elliott`, "Elliott wave position", so the five lists count once in the Top list.

**Bench snapshot** (prices to 4 Dec):

| List | Count |
|---|---|
| wave 2 | 15 |
| wave 4 | 28 |
| early wave 3 | 189 |
| ABC | 176 |
| confluence 3+ | 112 |

- The lists add 520 items, 69 KB gzipped of a 1,056 KB payload.
- The whole build takes 1.2 s.
- 48 of the Top list's 200 stocks carry the Elliott family.

**Stock summary.** `glance.py` gains `SECTIONS["elliott"]`, and `StockGlance.tsx` shows an "Elliott Wave" tile: the daily count, its zone, where it fails, and every timeframe's count. Display only.

**Isolation.** The tables are now read by the route, the Opportunity lists and the stock summary. The isolation test allows exactly these and still forbids any score, gate, Combined, Stage or Decision module.

**Checks:**
- `tests/technical/test_opportunity_elliott.py`: each list, the exclusion of falling, illiquid and broken counts, wording, keys, the family counted once, and the stock summary.
- Browser case X6: the group, the Early wave 3 list's columns, and a stock's parts.

## E6: how past readings went
**What it does.** `elliott/backtest.py` replays every stock with prices over about 5.5 years:
- daily candles every 5 bars, weekly candles every bar;
- each reading made by the engine on the candles up to then, with the previous count carried forward as the scan does.

A count is recorded the first time it is seen (setup, anchor, direction). Only then does the code look forward: 60 daily or 13 weekly candles, wicks included. A candle that reaches both levels counts as failed.

| Recorded | Held | Failed |
|---|---|---|
| W2 testing its zone | passes the end of wave 1 | the count's invalidation |
| W4 testing its zone | passes the end of wave 3 | the count's invalidation |
| early W3 (before its zone) | reaches 161.8% of wave 1 from the end of wave 2 | the count's invalidation |
| C at its zone (a developing wave at its zone reads "near projection") | a 38.2% retracement of B→C | more than 1 ATR past the zone's far edge |

**Chance.** "Chance" is what a coin-flip walk gives over the same two distances (down / (up + down)). A held rate is read against it.

**Storage and display:**
- Results go to `elliott_baseline` (migration **0087**). Each row is one (timeframe, setup, direction, group), with groups all / zone:1 / zone:2 / zone:3+ / nifty500.
- The run is weekly, after the trendline backtest (`weekly.sh` and `nightly._WEEKLY` change together). It skips quietly until 0087 is applied.
- Route: `/elliott/baseline`.
- Display: the tab's "How past readings went" card, plus one line in a stock's detail for its own setup.

**Caveats, stated with it:**
- **Not used to set any rule.**
- **Survivorship:** delisted stocks are missing.
- **Overlap:** one stock's readings overlap in time.

**Checks:**
- `tests/technical/test_elliott_backtest.py`: levels, first-reached outcome, aggregation, causality of the replay, the route, and the skip without the table.
- Browser case X7.

**Production (user approved, 11 Dec 2026):** 0087 applied. The first run took 437 s over 2,383 stocks and 61,877 readings, and matched the bench run within about 2 points per row.

## E7: triangles and double threes
These were deferred at the E1 review until after E6. Sources: EWF theory page (read again 11 Dec 2026) and F&P.

**Contracting triangle A-B-C-D-E.** EWF lists four types: ascending, descending, contracting and expanding. Ascending and descending are contracting triangles with one flat side.
- **Counted:** contracting, ascending and descending. Expanding triangles are not counted.
- **Hard rules (F&P):**
  - C does not go beyond A's end;
  - D does not go beyond B's end (equal is allowed, which covers a flat side);
  - E does not go beyond C's end;
  - B is no larger than 161.8% of A (HOUSE, the bound used for every correction).
- **Setups:** TRI_D (D forming), TRI_E (E forming), TRI_DONE (triangle complete, thrust running). The thrust point is labelled "thrust".
- **Fibonacci:** EWF gives no ratios between a triangle's waves.
  - F&P: alternate waves are typically related by 61.8%. So D = 61.8 / 76.4% of B, E = 61.8 / 76.4% of C, and each wave is also measured against the wave just before it (HOUSE).
  - E's zone also takes the line through the ends of A and C, read at E's candle.
  - The thrust is 61.8 / 100% of the widest part (wave A) from E's end. EWF: "Wave 5 is often about as long as the widest part of the triangle".
- **Guidelines scored:**
  - volume lighter in C, D and E than in A, B and C (EWF: "decreasing volume and volatility");
  - E near the A–C line (channel part);
  - on the intermediate degree, every leg a three (EWF: "each subdivided into three waves").
- **Direction:** the next move after E is the thrust, against wave A. That direction is both the implication and the larger trend.

**Double three W-X-Y.** EWF: "a sideways combination of two corrective patterns … joined by a connecting wave X".
- **Where it is counted:** on one degree a W-X-Y is three legs, and only the subdivision tells it from a zigzag. So it is counted on the **intermediate degree only**, and only when W holds 3 minor legs (7 when W is itself a double three).
- **Hard rules:**
  - Y no larger than 161.8% of W (EWF: "Wave Y can not pass 161.8% of wave W"). While Y runs, this is a cap shown with the invalidation, like the W5 cap.
  - X no larger than 161.8% of W (HOUSE; EWF: "Wave X can be any corrective structure").
- **Setups:** X (forming), Y (developing), WXY_DONE (complete, a new leg running).
- **Fibonacci (EWF):**
  - X = 50 / 61.8 / 76.4 / 85.4% of W;
  - Y = 61.8 / 100 / 123.6% of W from X's end, plus a retracement of the wave before;
  - once done: the end of X, and 38.2 / 50 / 61.8% of the W→Y move.
- **Not counted:** triple threes (W-X-Y-X-Z).

**Rare: alternates only.** Both patterns score RARE_FACTOR (0.85) lower. As with diagonals and running flats, they can be the primary only when no common count passes the rules (EWF-M: simplest pattern first). Today's primaries therefore do not change. The new patterns appear as alternates, or fill a count where none passed before.

**Where they show:**
- the tab's count filter (Wave X forming, Wave Y developing, Double three complete, Triangle wave D/E forming, Triangle complete), with chips WXY✓, △D, △E and △✓;
- the "Correction completion" preset;
- the detail and chart labels;
- **Draw on chart**, which uses the existing Elliott triangle (ABCDE) and double combo (WXY) tools. A triangle's thrust extension measures A backwards from E;
- the Opportunity list `ew_abc`, now "Elliott correction completing": Y at its zone, a triangle's E at its zone, or a double three or triangle just complete;
- the stock summary.

**Not in E6's history.** The historical check still records only W2, W4, W3 and C. Rare patterns are rarely primary, so a history of them would be thin.

**Checks:**
- `tests/technical/test_elliott_patterns.py` (21): each rule, exact levels, invalidation and the Y cap, the triangle and double three as alternates on synthetic paths with their mirror, the subdivision a double three needs, and the rare-only-when-alone rule.
- One new Opportunity test, and 2 new drawing tests.
- Browser case X8.

## Tests
`tests/technical/test_elliott_scan.py` covers:
- agreement and the lower-timeframe turn;
- every ranking part;
- wick invalidation after the stored candle, the W5 cap, and the skip after a split;
- the change log, and the five-candle Invalidated window;
- the live recompute set;
- one stock end to end on synthetic candles, stored timeframes lending their direction, and a count that still holds staying primary;
- a two-stock scan rolled back;
- the routes and epochs;
- an unscanned timeframe;
- isolation: only the screener's route and the chart import the engine, and only the route reads its tables.

The database tests skip where 0086 is not applied. They were run on the bench.

`tests/technical/test_elliott_engine.py` uses synthetic price paths built from exact ratios. It covers:
- swings: alternation, the provisional last point, causality (adding candles never moves a confirmed pivot), and the % floor;
- each hard rule and its message, the diagonal exception and the W5 cap;
- zigzag and regular, expanded and running flats;
- exact relationship prices;
- no confluence from one base, and a zone ahead preferred to one passed;
- the invalidation table and the status sequence;
- ratio fit;
- the textbook impulse up and its mirror, and wave 3 after a wave 2 in its zone;
- running-leg momentum, determinism and distinct alternates;
- short history, the wording, the EWO formula and the chart's EWO study.
