# Drawing parity: D0 and D1 execution plan

Follows [TRADINGVIEW_DRAWING_PARITY_AUDIT.md](TRADINGVIEW_DRAWING_PARITY_AUDIT.md). Only D0 (hands-on checks) and D1
(test harness) are in scope; D2 onward waits for a separate approval. Plan date: 7 Dec 2026.

**Ground rules for both phases**
- No feature changes. D1 touches application code in only two places (section 2.5), neither of which changes behaviour.
- Production is never stopped, restarted or written to. Browser tests run on the bench database with their own
  backend and dev server, on separate ports.
- No new npm or Python dependencies. Unit tests use Node's built-in test runner (`node --test`) with the esbuild
  that Vite already ships. Browser tests use the Playwright already installed in the backend's environment.
- Tests in D1 **pin today's behaviour**, including the known mismatches. Each mismatch test is tagged
  `KNOWN-MISMATCH (D3)`, so the D3 fix has to flip it on purpose, and nothing changes silently.

## 1. D0: hands-on checks in TradingView

### 1.1 Method (your choice)
- **A. Through the TradingView Desktop connection** (the `tradingview` MCP server).
  - Today: not running (`tv_health_check`: "CDP connection failed").
  - With your go-ahead I launch it (`tv_launch`). It uses your logged-in TradingView app.
  - I work in a new layout named "D0 check" on one NSE stock (RELIANCE, 1D), place each tool, read its points and
    properties with `draw_list` / `draw_get_properties`, and take screenshots for my own reference only.
  - I delete every drawing and the layout at the end.
  - Nothing is published, and no alerts or orders are touched.
- **B. Manual:** you go through the checklist in 1.2 in the browser and note the answers; I record them.

TradingView screenshots stay in the session scratch folder, not in the repo (TradingView's interface is theirs). Only
the textual answers go into the record.

### 1.2 Checklist

Each line says what to observe and what it decides.

| # | Item | Observe in TradingView | Decides |
|---|---|---|---|
| V1 | Schiff pitchfork origin | place A, B, C; read the median line's start point | `fork()` for schiff (D3) |
| V2 | Inside pitchfork origin | as V1 | `fork()` for inside (D3) |
| V3 | Pitchfork level sets | default extra line sets and their ratios; maximum sets | levels editor defaults (D5) |
| V4 | Disjoint channel | number of clicks; whether the second line is parallel to the first; handles | geometry (D3) |
| V5 | Fib wedge | number of clicks; what each point is | placement (D3) |
| V6 | Fib circles | circle centre (first point or the line's midpoint); the 11 default levels | geometry and defaults (D3, D5) |
| V7 | Default levels | the default level list and which levels are on for: Fib retracement, trend-based Fib extension, Fib channel, Fib time zone, speed fan (price and time), speed arcs, wedge, pitchfan, trend-based Fib time, Gann box (price and time), Gann square fixed and Gann square (levels, fans, arcs), Gann fan | levels editor defaults (D5, D6) |
| V8 | Sector | clicks; whether point 2 is forced level with point 1; shape drawn | geometry (D3) |
| V9 | Sine line | whether the wave draws backwards before the first point | geometry (D3) |
| V10 | Time cycles | shape between cycle lines (semicircle or other); fill | geometry (D3) |
| V11 | Elliott waves | wave-degree options and how labels change with degree; per-tool settings | D9 |
| V12 | Head and shoulders | number of points; labels; neckline | D3/D9 |
| V13 | Regression trend | default deviations and source; Pearson's R placement | D7 |
| V14 | Anchored VWAP | settings: source, bands, multipliers | D8 |
| V15 | Volume profiles | default rows and layout, value area %, volume type, extend | D8 |
| V16 | Long/short position | default target and stop distance, default width, fields shown | D7 |
| V17 | Cypher | which ratios are printed and on which legs | D3 |
| V18 | Default colours | default line colour of the main tools (we use gold for all) | D2 |
| V19 | Magic cursor | what it shows | D14 |
| V20 | Path | whether an arrowhead is drawn at the end by default | D3 |

**Output:** `docs/development/D0_TRADINGVIEW_VERIFICATION.md`, one row per item with the observation, the method
(connection or manual) and the date. The audit's "Verify" rows are then updated to Match or Mismatch.

**D0 is done when:** all 20 items have an answer. Any item that can't be observed is recorded as "not observable"
with the reason, and stays open for your decision.

## 2. D1: regression safety net

### 2.1 Layers
1. **Unit tests (Node):** geometry, values, hit-testing, coordinate mapping and pure interaction rules for all 87
   tools. Fast (target under 30 s), with no browser and no database.
2. **Backend tests (pytest):** drawing storage and rules that the larger settings in D2 will rely on.
3. **Browser tests (Playwright, bench):** placement, drag, resize, zoom, pan, timeframe change and reload through
   the real chart.

### 2.2 Unit-test fixtures
- **Candles:** 300 synthetic daily candles at fixed times (epoch step 86,400 s). The prices follow a known formula,
  so every value has a hand answer: up 1.0 a day with a 4-point high–low range, volume 1,000 + 10 × index.
- **Mapper:** linear and deterministic. `toX(t) = (index of t) × 10`, extrapolated past the last candle at one bar
  per 86,400 s. `toY(p) = 1,000 − 2p`. `fromX` and `fromY` are the inverses, and `snap` rounds to the nearest candle.
- **Canvas:** a recording fake of `CanvasRenderingContext2D` (every call and the state it set), so rendering is
  checked without a browser.
- **Points:** canonical points per tool from its `need`. 1 to 7 points at chosen candles; −1 (path, polyline,
  ghost feed) gets 4 points; 0 (brush, highlighter) gets 6.

### 2.3 Unit test cases

| ID | Area | Case | Pass when |
|---|---|---|---|
| U1 | Registry | count, unique kinds, groups, `need` per kind | 87 tools; no duplicates; every group in `GROUP_ORDER`; `need` table equals the pinned table |
| U2 | Geometry snapshot | `geom()` of every tool on its canonical points | equals the committed snapshot; changing it needs `--update` and shows up in the diff |
| U3 | Render robustness | `render()` of every tool with full points, every partial count (the draft states, 1 to need−1), points off-screen, and empty `text` | never throws; at least one stroke or fill for full points |
| U4 | Fib retracement | level prices for P1 = 100, P2 = 200 | 0 → 200, 0.236 → 176.4, 0.382 → 161.8, 0.5 → 150, 0.618 → 138.2, 0.786 → 121.4, 1 → 100 |
| U5 | Fib extension | P1 = 100, P2 = 200, P3 = 150 | 1.618 → 311.8; 0.618 → 211.8 |
| U6 | Levels parsing | `levels()` on "0, 0.5,x,1.618" and on "" | [0, 0.5, 1.618] and the defaults |
| U7 | Regression | `regression()` on the fixture between candles 10 and 60 | slope, intercept and σ equal the closed-form least squares within 1e−9 |
| U8 | Info line stats | change, %, bars, days, angle for two fixed points | equal hand values |
| U9 | Measure | `measure()` over candles 20–40 | price change, %, close-to-close, bars, sessions, deepest fall and largest rise equal hand values |
| U10 | Parallel channel | third point offset | the second line equals the first shifted by the offset at both ends |
| U11 | Pitchfork origins (pinned) | `fork()` for the 4 variants | origins as today: original = A; schiff = (A.x, mid price A–B); modified = mid(A, B); inside = mid(A, C) **KNOWN-MISMATCH (D3) pending V1/V2** |
| U12 | Gann fan | rays for P1 = (0, 0), P2 = (100, −100) | 1x1 passes through P2; 2x1 and 1x2 have twice and half its slope |
| U13 | Harmonic ratios | `r()`, `harmonicRatios`, `cypherRatios` on fixed X..D | equal hand ratios to 3 decimals; Cypher C is **KNOWN-MISMATCH (D3) pending V17** |
| U14 | Cycles | `cycleXs()` spacing | equal spacing; first line at P1 |
| U15 | Positions | `build()` for long and short at entry 100 | target 103 / stop 98.5 (long), target 97 / stop 101.5 (short), end 20 bars later; risk/reward 2.00 |
| U16 | Anchored VWAP | `vwapLine()` from candle 50 | the last value equals Σ(hlc3 × v) ÷ Σv by hand |
| U17 | Volume profile | `profileRows()` over candles 0–99 | total of rows equals total volume; the POC row is the largest; the value area holds ≥ 70% |
| U18 | Bars pattern | `ghostBars()` | as many bars as source candles; the first opens at P3's price |
| U19 | Polyline closing (pinned) | geometry with 3+ points | closed today **KNOWN-MISMATCH (D3)** |
| U20 | Hit-testing | for every tool: a point on its geometry, and a point 30 px away | hit and miss respectively (the "on" point is taken from its own segment midpoint, box centre or circle edge) |
| U21 | Hit priority | two overlapping drawings with different `z` | the higher `z` is picked |
| U22 | Coordinates | Mapper round trips: t → x → t and p → y → p; future times beyond the last candle; snap to the nearest candle | exact for candle times; future times extrapolate at one bar per step; snap picks the nearest |
| U23 | Magnet | snapping with magnet off, weak (within and beyond 14 px), strong, and snap-to-indicators | off keeps the raw price; weak snaps within 14 px only; strong always snaps to the nearest O/H/L/C; indicators add their values |
| U24 | Drag rules | whole-drawing move by (dx, dy); handle move; horizontal line keeps its time; vertical line keeps its price | points move exactly as specified |
| U25 | Visibility filter | `tf_scope` "all" vs one timeframe; replay cutoff; hidden flag; hide-positions | the shown set equals the expected set |

U23 to U25 test logic that lives today inside the effect in `useDrawings.ts`; section 2.5 explains how it becomes
testable.

### 2.4 Backend test cases (pytest, run in the normal suite)

| ID | Case | Pass when |
|---|---|---|
| B1 | Every kind saves and reloads (exists) | unchanged |
| B2 | `style` with unknown and nested keys round-trips unchanged | the JSON read back equals the JSON sent (D2 will add keys) |
| B3 | `points` count limits | 0 points and more than the maximum are refused; 1 to the maximum are accepted |
| B4 | Stale version | saving with an old version is refused (the "changed in another tab" path) |
| B5 | `tf_scope` | "all" and a timeframe round-trip |
| B6 | Per-user isolation | user B can't list, change or delete user A's drawing |
| B7 | Delete | deleted drawings are gone from the list; deleting twice is harmless |

Tests that already exist are kept. Only the missing cases are added.

### 2.5 The two application-code touches (no behaviour change)
1. **Extract the pure interaction rules** from the effect in `useDrawings.ts` into a new
   `drawings/interaction.ts`: point snapping (magnet), drag maths, and the visibility filter. `useDrawings.ts` calls
   them exactly as it does the inline code today. The browser tests below run before and after the extraction, and
   must give identical results.
2. **A test-only hook:** when the app is built in an `e2e` mode, the chart exposes
   `window.__drawingsTest = { project(points) → pixels, drawings() }`, so browser tests can find a drawing's handles
   after zoom and pan. In the normal build the code is removed at build time; this is checked by searching the
   production bundle for the hook's name.

### 2.6 Browser tests (bench only)

**Set-up**, all new files with no dependencies:
- `frontend/vite.e2e.config.ts`: a second dev server on port 5184, proxying to 3012, in mode `e2e`.
- `backend/scripts/e2e_drawings.sh` starts:
  - a bench backend on port 3012 with `bench_env.sh` and `PUBLIC_URL=http://localhost:5184` (set in the process,
    never written to `.env`), under the network guard the earlier smokes used;
  - the e2e dev server;
  - the tests, then stops both.
- The tests sign in as a dedicated bench test user and remove that user's drawings before and after.
- The production servers on 5174 and 3002 are untouched.

| ID | Case | Pass when |
|---|---|---|
| E1 | Place every tool (87) from the rail: the clicks it needs; double-click to finish path, polyline and ghost feed; drag for the brushes | each saves one drawing of its kind with the expected number of points (positions: 3 after `build`) |
| E2 | Reload the page | the same drawings with identical points (time exact, price within 1e−6) |
| E3 | Move a whole trendline, rectangle and Fib retracement by 40 px | every point moves by the same time and price; undo restores; redo re-applies |
| E4 | Drag one handle of a trendline, a channel's third point and a pitchfork's B | only that point changes |
| E5 | Zoom (wheel) and pan (drag) | the handles' pixel positions from `__drawingsTest.project` follow the candles, and clicking at a projected handle still selects the drawing |
| E6 | Change timeframe 1D → 1W → 1D | an "all timeframes" drawing keeps its times and prices; a "1D only" drawing hides on 1W and returns on 1D |
| E7 | Lock, eraser, Delete key, hide from the object tree | locked: can't drag or erase; unlocked: erased; Delete removes the selected; hidden stays hidden after reload |
| E8 | Strong magnet | a horizontal line placed near a candle's high gets exactly that high (checked against the candles API) |
| E9 | Replay | a drawing placed after the replay point is hidden until replay passes it |
| E10 | Load and pan with 200 drawings | recorded as a baseline (frame time while panning); not a pass/fail gate in D1 |

### 2.7 Running
- `cd frontend && npm run test:drawings`: unit tests (U1–U25). A new `scripts` entry in `package.json`; no
  dependency changes.
- `cd backend && uv run pytest tests -q`: includes B1–B7, as now.
- `cd backend && scripts/e2e_drawings.sh`: browser tests (E1–E10). Run before every drawing phase; not part of the
  default pytest run.
- `HOW_TO_RUN.md` gets the three commands.

### 2.8 D1 is done when
- U1–U25 pass on today's code, with the known mismatches tagged; the unit run takes under 30 seconds.
- B1–B7 pass in the full suite.
- E1–E9 pass for 87 of 87 tools on the bench, and E10's baseline is recorded.
- The extraction in 2.5 leaves E1–E9 results identical before and after.
- The production bundle doesn't contain the test hook.
- No production restart, no production database writes, no new dependencies.
- One commit, with the results summarised in the audit document.

## 3. Your decisions (7 Dec 2026), recorded

1. **Indicator removed:** hide its pane drawings; restore them when the same indicator configuration returns.
2. **New drawing sync:** global by default (today's behaviour).
3. **Position calculations:** yes (account size, risk, quantity, P&L), never orders. The drawing labels them as
   theoretical and keeps them apart from broker P&L and holdings, which it never reads.
4. **Test runner:** Node scripts with the existing esbuild; no new dependency unless necessary.
5. **D0:** manual or through the TradingView Desktop connection.
6. **Order:** D0, D1, D2, D3, D5, D4, D7, D6, D8, D9, D10, D11, D12, D13, D14. D13 starts only after the settings
   framework and the test harness are stable, and isn't mixed with other work.

## 4. What I need from you to start
1. **D0 method:** A (I launch TradingView Desktop and use a temporary "D0 check" layout, deleted afterwards) or
   B (manual checklist)?
2. **D1's two code touches** in 2.5 (the extraction and the e2e-only hook): approved?
3. **A second dev server on port 5184 and a bench backend on port 3012** while the tests run: approved?
