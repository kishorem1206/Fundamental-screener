# TradingView drawing tools: functional parity audit

Audit date: 7 Dec 2026. Branch: `tradingview-workspace` (W3 commit and W4 commit `c9c67a6` are the baseline).
Scope: every registered drawing tool, the cursors and the global drawing controls, compared with TradingView's own
Help Center documentation. No application code was changed for this audit.

## 1. How to read this document

**Method**
1. Every tool's code was read: the registry and renderer in
   [tools.ts](../../frontend/src/pages/technical/chart/drawings/tools.ts) (867 lines), interactions in
   [useDrawings.ts](../../frontend/src/pages/technical/chart/drawings/useDrawings.ts), rendering in
   [DrawingsPrimitive.ts](../../frontend/src/pages/technical/chart/drawings/DrawingsPrimitive.ts), the settings bar
   [DrawingBar.tsx](../../frontend/src/pages/technical/chart/drawings/DrawingBar.tsx), the
   [ObjectTree.tsx](../../frontend/src/pages/technical/chart/drawings/ObjectTree.tsx), the
   [LeftRail.tsx](../../frontend/src/pages/technical/chart/shell/LeftRail.tsx), the measure numbers
   [measure.ts](../../frontend/src/pages/technical/chart/drawings/measure.ts), storage
   [store.py](../../backend/app/technical/chart/store.py) and `ChartDrawing` in
   [models.py](../../backend/app/infrastructure/database/models.py), drawing alerts
   [alerts.py](../../backend/app/technical/chart/alerts.py), and the tests
   [test_chart_w3.py](../../backend/tests/technical/test_chart_w3.py).
2. Every individual TradingView Help Center page linked from the index page was opened, plus the nested pages on
   cloning, interval visibility, templates, layouts and drawing sync (sources in section 11).
3. Each tool was compared on placement, geometry, settings, displayed values, interactions and storage.

**Status words**
- **Match**: what TradingView documents is there and behaves the same.
- **Partial**: the tool works, but documented settings, values or interactions are missing.
- **Mismatch**: the tool does something different from what TradingView documents (geometry, placement or behaviour).
- **Missing**: not built.
- **Verify**: TradingView's page is silent or contradicts itself; a hands-on check in TradingView is needed before
  changing anything.

**Severity** (what the gap costs the user)
- **High**: wrong geometry or numbers, or a core workflow that cannot be done.
- **Medium**: a documented setting or value that matters for analysis is missing.
- **Low**: cosmetic or convenience.

**Priority**: P1 (next), P2, P3. **Complexity**: S (hours), M (a day or two), L (several days), XL (a phase on its own).

**What TradingView's pages don't say.** Almost no page states default values: colours, level lists, deviation
values and row counts are rarely given. Where this audit quotes a default, it is marked "not documented" and needs
the hands-on check in section 9 (D0).

**Decisions this audit keeps:** 2,624 active stocks; 5 minutes is the finest timeframe; drawings stay in
`chart_drawings`; private Idea notes replace X posts; nothing ever places an order.

## 2. Registry reconciliation

**The registry has 87 tools, not 84.** The "84" quoted earlier was a rough text count of the word `kind` in
`tools.ts`. The real count comes from loading `TOOLS` from the bundled registry:

| Group | Count | Kinds |
|---|---:|---|
| lines | 9 | trendline, ray, info_line, extended_line, trend_angle, hline, horizontal_ray, vline, crossline |
| channels | 4 | channel, regression, flat_channel, disjoint_channel |
| pitchforks | 4 | pitchfork, schiff_pitchfork, modified_schiff_pitchfork, inside_pitchfork |
| fib | 11 | fib_retracement, fib_extension, fib_channel, fib_time_zone, fib_speed_fan, trend_fib_time, fib_circles, fib_spiral, fib_speed_arcs, fib_wedge, pitchfan |
| gann | 4 | gann_box, gann_square_fixed, gann_square, gann_fan |
| patterns | 6 | xabcd, cypher, abcd, triangle_pattern, three_drives, head_shoulders |
| elliott | 5 | elliott_impulse, elliott_correction, elliott_triangle, elliott_double_combo, elliott_triple_combo |
| cycles | 3 | cyclic_lines, time_cycles, sine_line |
| forecast | 6 | long_position, short_position, position_forecast, bars_pattern, ghost_feed, sector |
| volume | 3 | anchored_vwap, fixed_range_vp, anchored_vp |
| measure | 3 | price_range, date_range, measure (Date and price range) |
| shapes | 10 | rect, rotated_rect, path, circle, ellipse, polyline, triangle, arc, curve, double_curve |
| brushes | 2 | freehand (Brush), highlighter |
| arrows | 4 | arrow_marker, arrow, arrow_up, arrow_down |
| text | 10 | text, note, price_note, pin, table, callout, comment, price_label, signpost, flag_mark |
| content | 2 | image, idea |
| emoji | 1 | emoji |
| **Total** | **87** | |

**Against TradingView's index page:**
- TradingView lists 6 cursors, 81 drawing tools (counting each pitchfork, Elliott wave and arrow mark separately)
  and 10 utilities.
- **One TradingView page becomes several of ours:**
  - Elliott waves: one page, our 5 tools;
  - Long and short position: one page, our 2;
  - Arrow marks: one page, our up and down;
  - Curve and double curve share a page.
- **Ours, not on the index:**
  - **Flag mark** has its own TradingView page (43000518085), just not on the index.
  - **Idea** (private note) replaces "X posts and ideas" (your decision).
  - **Emoji** is our "Icons", which TradingView names on the index without a help page.
- **On the index, not ours:**
  - **Magic cursor:** missing.
  - **X posts and ideas:** left out by decision.
  - **Price range and Date range:** these are ours. They're documented on TradingView's Date and price range page.
  - **Measure** is a utility in TradingView. Ours is a rail button that opens the three measurers.
- **The backend accepts every kind:** `store.KINDS` contains every registry kind, checked by
  `test_every_registry_tool_is_a_known_kind`. Nothing is unregistered or orphaned.

## 3. The baseline in one page

- **Storage** (`chart_drawings`): `id, user_id, stock_id, tf_scope ("all" or one timeframe), kind, points [{t, p}],
  style (JSON), text, locked, version, updated_at`.
  - Points are candle time and price, never pixels.
  - `style` is free JSON. Today it holds `color, width, dash, fill, size, hidden, z`.
  - Every gap below can be closed by adding keys to `style` (or text), so the database structure doesn't need to
    change. Section 8 lists the one place where a column would be cleaner, and the JSON alternative.
- **Rendering:** one Lightweight Charts series primitive on the price series (pane 0). Each tool has
  `geom()` (hit-testing) and `render()` (canvas).
- **Interaction:**
  - Placement uses `need` points: 0 means a drag, −1 means "until double-click or Enter".
  - A drawing can be selected, moved whole, or reshaped by any point handle.
  - Delete/Backspace deletes; Esc cancels; right-click selects.
  - Undo and redo keep 100 steps.
  - Magnet modes are weak (14 px), strong, and snap to indicators.
  - Stay in drawing mode, lock, hide and remove all work.
  - Drawings stay correct through replay, and are hidden on price-built chart types (Renko and so on).
- **Settings:** one inline bar for a selected drawing, with colour, width, dashed, fill (some tools), font size
  (text tools), text or levels, "all timeframes / this timeframe only", order, lock, hide, alert (12 kinds) and
  delete. There is no settings dialog and no double-click to open settings.
- **Tests:**
  - **Backend:** every kind saves and reloads, the table holds 2,000 characters, images are per user.
  - **Not tested:** geometry, placement, rendering or hit-testing. The frontend has no unit-test runner.

## 4. Cross-cutting gaps (most per-tool gaps are one of these)

| ID | Gap (TradingView documents it, we lack it) | Tools affected | Severity | Complexity |
|---|---|---|---|---|
| G1 | **Settings dialog with tabs** (Style, Text, Coordinates, Visibility; Inputs where a tool has them), opened by double-click, the floating toolbar or the right-click menu | all 87 | High | L |
| G2 | **Line style set**: opacity, solid/dashed/dotted (we have dashed only), left/right end (normal/arrow), Middle point, Price labels on the axis | line family (trendline, ray, extended, info, angle, arrow, horizontal, vertical, curves, channels) | Medium | M |
| G3 | **Stats on lines**: checkboxes for price range, % change, change in ticks, bars, date/time range, distance, angle; stats position (left/centre/right/auto); "always show stats" (otherwise shown only when selected) | trendline, ray, extended, info line, trend angle, arrow | Medium | M |
| G4 | **Text on any drawing** (Text tab): toggle, text, colour, opacity, size, bold, italic, alignment along the line or inside the shape, wrap; edit text by clicking it on the chart | lines, channels, rectangle, text tools | Medium | M |
| G5 | **Background separate from the line**: toggle, own colour, opacity (ours: the line colour at a fixed alpha of 0.08 to 0.12, on or off) | every filled tool | Medium | S |
| G6 | **Extend** left / right / both / none | trend tools, channels, Fib, rectangle, curves | Medium | S |
| G7 | **Levels editor**: per level on/off, value, colour, opacity; "use one colour"; background between levels; prices on/off; levels as values or %; label position; Reverse; up to 24 levels (Fib) or 9 line sets (pitchfork). Ours: comma-separated numbers in the text box for some tools, fixed lists for others | 11 Fib, 4 pitchforks, 4 Gann, pitchfan | High | L |
| G8 | **Coordinates tab**: type the price and bar of each point (and the angle for Trend angle) | all with points | Medium | M |
| G9 | **Visibility by interval**: per unit (minutes, hours, days, weeks, months) with ranges, presets from the right-click menu, and several drawings at once. Ours: all timeframes or exactly one | all | Medium | M |
| G10 | **Shift while drawing**: 45° line (trendline), square (rectangle), circle (ellipse), round circles (Fib circles); Shift-drag keeps the price/bar ratio (Gann square) | trendline, rectangle, ellipse, Fib circles, Gann square | Low | S |
| G11 | **Clone and copy**: Ctrl/⌘-drag clones; Ctrl+C / Ctrl+V copy and paste (also from the right-click menu); multi-selected drawings clone together | all | Medium | M |
| G12 | **Multi-select** (on the chart and in the object tree), then act on all of them: visibility, template, delete | all | Medium | M |
| G13 | **Drawing templates**: save a drawing's settings by name, apply to new or existing drawings, apply to several drawings of the same type at once | all | Medium | M |
| G14 | **Drawing sync choice**: off (this chart only), within the layout, or global (every layout). Ours behaves as global, always: a drawing belongs to the user and stock, so every chart of that stock shows it | all | Medium | M |
| G15 | **Drawings in indicator panes** (trendline on RSI, level on MACD). Ours: drawings exist only on the price pane | all line/shape tools | High | XL |
| G16 | **Alerts on more drawings**: TradingView documents alerts on Fib retracement (crossing a level, entering between two levels), trend-based Fib extension, long/short positions (entry, target, stop) and rectangles (enter/exit). Ours: lines, horizontal lines, channels, rectangles, price range | Fib, positions, rectangle | Medium | M |
| G17 | **Object tree grouping** and visual order through the right-click menu | all | Low | M |
| G18 | **Geometry tests**: none today; every fix below needs one | all | High (risk) | M |

## 5. Tool-by-tool audit

Columns:
- **Ours**: line in `tools.ts`, and what it does today.
- **TradingView**: the documented behaviour that matters.
- **Gaps**: G-numbers from section 4, plus the tool's own.
- Severity, priority, complexity.
- **Accept when**: the acceptance test.

TradingView links are `https://www.tradingview.com/support/solutions/<id>/`.

### 5.1 Lines

| Tool | TV doc | Ours | TradingView | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|---|
| Trendline | 43000518095 | :97, two points, colour/width/dash; alerts | line set (G2), stats (G3), Text tab (G4), Coordinates, Visibility, Shift = 45°, alerts | Partial | G1 G2 G3 G4 G6 G8 G9 G10 | Med | P1 | M | each stat equals a hand calculation from the two points; Shift snaps to 45° on screen; arrow ends draw; text sits at the chosen alignment |
| Ray | 43000518113 | :99, extends from P1 through P2 | as trendline, extends one way | Partial | G1 G2 G3 G4 G8 G9 | Med | P2 | S (after trendline) | as trendline |
| Info line | 43000791601 | :101, change, %, bars, days and angle always shown | Extend left/right, stats on/off and position, "always show", text formatting of the box | Partial | G1 G2 G3 G6 | Med | P2 | S | stats box hides when unselected unless "always"; extend works |
| Extended line | 43000518131 | :110, both ways | as trendline plus an Extend switch (off shows the ends) | Partial | G1 G2 G3 G4 G6 | Low | P3 | S | extend off shows a finite segment |
| Trend angle | 43000791602 | :113, angle arc and degrees | extend dropdown, middle point, price labels, stats, **Coordinates: Price 1 + angle** | Partial | G1 G2 G3 G6; angle entry | Med | P2 | M | typing 30° sets the slope so the screen angle reads 30.0° |
| Horizontal line | 43000518124 | :123, price at the right edge; alerts; ⌥H | line, price label on the axis, Text tab, Coordinates, alerts | Partial | G1 G2 (axis label) G4 G8 | Med | P1 | S | price label sits on the price axis, not inside the pane |
| Horizontal ray | 43000518121 | :126, from the point to the right; ⌥J | as horizontal line | Partial | G1 G2 G4 G8 | Low | P2 | S | as horizontal line |
| Vertical line | 43000518093 | :129, ⌥V | **Extend through indicator panes**, time label on the time axis, Text with alignment and orientation | Partial | G1 G2 G4; spans panes | Med | P2 | M | the line crosses every pane; date on the time axis |
| Crossline | 43000477747 | :131, ⌥C | price and date labels on the axes (can be turned off) | Partial | G1 G2 (axis labels) G8 | Low | P3 | S | axis labels show the cross point |

### 5.2 Channels

| Tool | TV doc | Ours | TradingView | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|---|
| Parallel channel | 43000518117 | :136, 3 points, fill 0.08 | extra levels (e.g. middle line) with custom ratios; extend left / extend right separately; background colour and opacity; Text; Coordinates with price offset; alerts | Partial | G1 G5 G6 G7 G8; middle line | Med | P1 | M | a 0.5 level draws the mid-line at half the offset; extend each side independently |
| Regression trend | 43000518108 | :147, ±2 SD on the close, fixed | **Inputs: upper and lower deviation, use upper / use lower, source**; base/up/down line styles; extend right; **Pearson's R** | Partial | G1; inputs; Pearson's R; G6 | **High** | P1 | M | with deviation 2 and source close the bands equal a NumPy least-squares fit ±2σ; R equals `numpy.corrcoef` |
| Flat top/bottom | 43000791603 | :161, 3 points | line plus start/end markers, extend, price labels, background, Text | Partial | G1 G2 G5 G6 G4 | Low | P3 | S | |
| Disjoint channel | 43000791604 | :172, **4 free points, two independent lines** | page says "two parallel trendlines that do not necessarily share the same starting points", placed in **3 clicks** | **Verify** / possible mismatch | G1 G5 G6; geometry | Med | P1 (D0) | S | after the hands-on check: placement and geometry as TradingView |

### 5.3 Pitchforks

All four share one settings dialog in TradingView, with a **Style dropdown that switches between Original, Schiff,
Modified Schiff and Inside without redrawing**. It also has:
- extend lines;
- median line style;
- additional line sets (two by default, up to nine, ratios editable, e.g. 0.25 / 0.382 / 0.5 / 0.618 / 1);
- use one colour;
- background with opacity;
- Coordinates for all three points;
- templates.

| Tool | TV doc | Ours (`fork()` :609) | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|
| Pitchfork | 43000518141 | :390, median from A through mid(B, C); tines; fill | Partial | G1 G5 G6 G7 G8; variant switch | Med | P2 | M | level sets at the ratios between the tines; switching the variant keeps the points |
| Schiff pitchfork | 43000518140 | origin = A's time, halfway between A and B in price | **Verify**: the page says the origin is half the vertical **and half the horizontal** distance between the first two points; the classic Schiff definition is half the price only | as above | Med | P1 (D0) | S | origin as verified |
| Modified Schiff | 43000791609 | origin = midpoint of A and B | Match (geometry), Partial (settings) | as above | Low | P2 | S | |
| Inside pitchfork | 43000518146 | origin = **midpoint of A and C** | **Verify / likely mismatch**: page says halfway between the **first two** points | as above | Med | P1 (D0) | S | origin as verified |

### 5.4 Fibonacci

| Tool | TV doc | Ours | TradingView | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|---|
| Fib retracement | 43000518158 | :355, **fixed levels** 0/.236/.382/.5/.618/.786/1 (`FIB_RET`), labels "% and price" | up to 24 editable levels with colour; trend line; levels line style; extend left/right; background between levels; **Reverse**; prices and levels (value or %) toggles; label position; text per level; font size; log-scale Fib; alerts (crossing a level, entering between two levels) | **Partial, High**: levels can't be edited, unlike our other Fib tools | G1 G5 G6 G7 G8 G16; log scale | High | P1 | L (shared with G7) | each level price = P2 + (P1 − P2) × level; Reverse swaps the direction; custom level 1.618 draws |
| Trend-based Fib extension | 43000518137 | :373, 3 points, **fixed** `FIB_EXT` | as retracement, 3 points | Partial | as retracement | High | P1 | (with G7) | level price = P3 + (P2 − P1) × level |
| Fib channel | 43000791610 | :404, 3 points, levels from the text box | levels grid with colours, extend dropdown, background, prices, values or %, horizontal and vertical label position, font size | Partial | G1 G5 G6 G7 | Med | P2 | (G7) | |
| Fib time zone | 43000518155 | :418, levels from the text box | per-line on/off, colour, style, value; use one colour; background; labels | Partial | G1 G5 G7 | Med | P2 | (G7) | lines at t0 + step × (0, 1, 2, 3, 5, 8, …) |
| Fib speed resistance fan | 43000518156 | :425, **one level list used for price and time** | **separate price-level and time-level lists**; labels left/right/top/bottom; grid on/off with style; background; Reverse | Partial | G1 G5 G7; separate lists; grid; reverse | Med | P2 | M | price rays and time rays come from their own lists |
| Trend-based Fib time | 43000518136 | :432, 3 points | trend line on/off and style; levels with colour; background; label position | Partial | G1 G5 G7 | Low | P3 | (G7) | |
| Fib circles | 43000518159 | :440, centre P1, radius \|P1P2\|, labels always | 11 levels by default; trend line; per-circle settings; levels on/off; coefficients as %; background; Shift for round circles | Partial; **Verify** the centre (TradingView may centre on the line's midpoint) | G1 G5 G7 G10 | Med | P2 (D0) | M | |
| Fib spiral | 43000791611 | :448 | line style; **Counterclockwise** | Partial | G1 G2; direction | Low | P3 | S | counterclockwise mirrors the spiral |
| Fib speed resistance arcs | 43000518157 | :451, half arcs only | up to 11 levels; trend line; background; labels L/R/T/B; **Full circles** | Partial | G1 G5 G7; full circles | Low | P3 | S | |
| Fib wedge | 43000518153 | :462, **3 points** (centre, edge 1, edge 2) | page says "drawn using **two points** that define the trend movement" | **Verify** | G1 G5 G7 | Med | P2 (D0) | S | placement as verified |
| Pitchfan | 43000518143 | :471, rays from P1 through levels on P2–P3 | median style, extra levels with colour, use one colour, background between rays | Partial | G1 G5 G7 | Low | P3 | (G7) | |

### 5.5 Gann

| Tool | TV doc | Ours | TradingView | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|---|
| Gann box | 43000518152 | :480, one level list for both axes, diagonals always, labels always, one fill | **separate price and time levels**; labels L/R/T/B; **two backgrounds** (between price levels, between time levels); use one colour; **Angles** on/off; **Reverse** | Partial | G1 G5 G7; separate lists; angles toggle; reverse | Med | P2 | M | price levels and time levels set independently |
| Gann square fixed | 43000791675 | :483, square from the larger side, fixed .25/.5/.75, two arcs | **Levels 0–5, Fans (8x1 … 1x8), Arcs (1x0, 1x1, 1.5x0 …)**, each on/off with colour; use one colour; background; reverse | Partial (no fans; fixed levels) | G1 G5 G7; fans; arc set | Med | P2 | M | each fan angle matches its ratio on the square |
| Gann square | 43000518149 | :486, as fixed, not squared | levels/fan/arcs on/off; reverse; **Shift-drag keeps the price/bar ratio**; **Ranges and ratio** text at the corners | Partial | as above; G10; ranges text | Med | P2 | M | corner text shows time range, price range and ratio |
| Gann fan | 43000518151 | :489, 9 rays 1x8 … 8x1, fixed | per-line on/off, colour, style; use one colour; background between rays; labels on/off | Partial | G1 G5 G7 | Med | P2 | S | 1x1 passes through P2; every ray hidden or shown on its own |

### 5.6 Patterns and Elliott waves

TradingView documents for every pattern:
- **Label**: text colour, font, size, bold, italic;
- **Border**: colour, thickness and, for the Cypher, style;
- **Background** (XABCD, Cypher, triangle pattern);
- **Coordinates** for each point;
- Visibility.

| Tool | TV doc | Ours | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|
| XABCD pattern | 43000569909 | :494, 5 points, ratio labels on XB, AC, BD, XD; filled triangles | Partial | G1 G4 (label font) G5 G8 | Low | P3 | S | ratios equal hand values (AB/XA, BC/AB, CD/BC, AD/XA) |
| Cypher pattern | 43000791680 | :495, B as XA, C as XA extension, D as XC | Partial; **check** the C ratio (the page defines C as an extension of XA of 1.13 to 1.414; ours computes \|AC\|/\|XA\|) | G1 G4 G5 G8 | Med | P2 | S | each ratio follows the page's definitions |
| ABCD pattern | 43000570202 | :496 | Partial | G1 G4 G8 | Low | P3 | S | |
| Triangle pattern | 43000570208 | :497, converging lines | Partial | G1 G4 G5 G8 | Low | P3 | S | |
| Three drives | 43000570172 | :498, 7 points | Partial (7 points match the page's Price 1–7) | G1 G4 G8 | Low | P3 | S | |
| Head and shoulders | 43000570149 | :499, 7 points, neckline through the troughs | **Verify**: the page documents no settings and no points | G1 | Low | P3 (D0) | S | |
| Elliott impulse, correction, triangle, double combo, triple combo | 43000653212 | :502–506, labels (1)…(5), (A)…(C) etc. | **Partial / Verify**: the page names the five tools and their labels, but documents no settings; TradingView's wave-degree selector (label notation by degree) is not on any page | G1 G8; degree | Med | P2 (D0) | M | labels change with the chosen degree |

### 5.7 Cycles

| Tool | TV doc | Ours | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|
| Cyclic lines | 43000518161 | :509, repeats forward across the view (up to 400) | Match (geometry); Partial (style) | G1 G2 G8 | Low | P3 | S | |
| Time cycles | 43000791682 | :512, half-ellipses between cycle lines, fill 0.06 | Partial | G1 G5 G8 | Low | P3 | S | |
| Sine line | 43000791685 | :520, drawn from the left edge to the right | Partial / **Verify** (the page says the wave "projects forward" from the anchors) | G1 G2 G8 | Low | P3 | S | |

### 5.8 Forecasting and measuring

Positions are drawings only and never orders, a standing rule. TradingView's inputs below are **calculations
shown on the drawing**; none of them connects to a broker.

| Tool | TV doc | Ours | TradingView | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|---|
| Long position / Short position | 43000475660 | :525, entry/target/stop (+3% / −1.5%, 20 bars), %, risk/reward, which level was reached first | **Inputs: account size, risk (amount or % of account), lot size, leverage, entry/target/stop, quantity precision.** Shows quantity, P&L, open and closed P&L, target and stop in price, % and ticks; compact stats; alerts (entry, then target or stop) | Partial | G1; inputs; quantity and P&L; ticks; compact stats; G16 | Med | P2 | M | quantity = risk ÷ (entry − stop), rounded to the precision; P&L at target = quantity × (target − entry) |
| Position forecast | 43000517004 | :527, dashed line and tag | **marks itself a success or failure** as price and time move on; source/target label colours | Partial | G1; success/failure | Med | P2 | S | success when price touches the target before the end time |
| Bars pattern | 43000517006 | :536, copies the bars between two times to a third point | colour and opacity, **Mirrored**, **Flipped**, **Mode** (bars or line with a price source) | Partial | G1; mirror; flip; mode | Low | P3 | S | |
| Ghost feed | 43000748168 | :542, candles along a path with a fixed wiggle | **Inputs: average high–low in ticks, variance**; body, edge and wick colours; up, down and backwards | Partial | G1; inputs; colours | Low | P3 | S | |
| Sector | 43000516995 | :545, wedge between rays P1→P2 and P1→P3, radius \|P1P2\| | **P2 stays level with P1 (to the right); P3 sets the projected price**; background, border | **Mismatch / Verify** | G1 G5; geometry | Low | P3 (D0) | S | |
| Anchored VWAP | 43000669764 | :557, hlc3 from the anchor, label | page documents colour and thickness only | Partial / **Verify** (bands and source are not on the page) | G1 G2 | Med | P2 (D0) | S | VWAP equals the hand sum of hlc3 × volume ÷ volume |
| Fixed range volume profile | 43000707985 | :566, the chart's candles spread evenly, 24 rows, 70% value area, POC | **lower-timeframe data** (first of 1, 5, 15 … minutes under 5,000 bars); **rows layout (number of rows / ticks per row), volume (total / up-down / delta), value area %, extend right**; up = close > open | Partial | G1; inputs; up/down/delta; extend; data source | Med | P2 | M | on a daily range inside the stored 5-minute history, rows come from 5-minute candles; total volume equals the range's volume |
| Anchored volume profile | 43000707989 | :569 | same inputs; anchor to the latest bar | Partial | as above | Med | P2 | (with FRVP) | |
| Price range | (Date and price range page) 43000516996 | :180, change and % | stats checklist (price, %, ticks), **extend horizontally**, border, background, label style, Text | Partial | G1 G4 G5 G6; stats | Low | P3 | S | |
| Date range | 43000516996 | :189, bars and days | bars, date/time range, **volume**, extend vertically | Partial | as above; volume | Low | P3 | S | volume equals the candles' sum |
| Date and price range | 43000516996 | :198, change, close-to-close, bars, sessions, deepest fall and largest rise (beyond TradingView's) | stats checklist, border, background, label style, Text | Partial (ours shows more) | G1 G4 G5 | Low | P3 | S | |

### 5.9 Shapes, brushes and arrows

| Tool | TV doc | Ours | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|
| Rectangle | 43000516984 | :247, fill 0.12 | Partial: TradingView has a **middle line**, **extend left and right**, Text inside (edit on the chart), Shift = square, alerts | G1 G4 G5 G6 G10 G16; middle line | Med | P1 | M | |
| Rotated rectangle | 43000791738 | :254, 3 clicks | Match (geometry); Partial (style) | G1 G5 | Low | P3 | S | |
| Path | 43000791739 | :260, finishes on double-click or Enter; **Esc cancels it** | **Mismatch**: TradingView finishes on double-click **or Esc** | finishing key; G1 | Med | P1 | S | Esc keeps the points placed so far |
| Circle | 43000662172 | :262, centre then radius | Match (geometry); Partial (style) | G1 G5 | Low | P3 | S | |
| Ellipse | 43000516988 | :269, bounding box of two points | Partial: Shift = circle | G1 G5 G10 | Low | P3 | S | |
| Polyline | 43000516986 | :272, **always closes once it has 3 points**; Esc cancels | **Mismatch**: TradingView closes only when the last point joins the first; double-click, right-click or Esc leaves it open | closing rule; G1 G5 | Med | P1 | S | an open polyline stays open; clicking the first point closes it |
| Triangle | 43000516814 | :275 | Match; Partial (style) | G1 G5 G8 | Low | P3 | S | |
| Arc | 43000516989 | :278, quadratic through a control point | Match as far as documented; Partial (style) | G1 G5 | Low | P3 | S | |
| Curve | 43000791740 | :284 | Partial: start/end markers, extend, background | G1 G2 G5 G6 | Low | P3 | S | |
| Double curve | 43000791740 | :287 | Partial (as curve) | as curve | Low | P3 | S | |
| Brush | 43000516987 | :240 | Partial: background fill | G1 G5 | Low | P3 | S | |
| Highlighter | 43000791735 | :242, semi-transparent | Match | none | none | none | none | |
| Arrow | 43000518134 | :224 | Partial: the trendline's full line, stats and Text set | G1 G2 G3 G4 G8 | Low | P3 | (with trendline) | |
| Arrow marker | 43000791736 | :217, text | Match as far as documented | G1 | Low | P3 | S | |
| Arrow mark up / down | 43000518087 | :226, :232; green and red | Match (TradingView: fixed size, colour can change, Text tab) | G1 G4 | Low | P3 | S | |

### 5.10 Text, notes and content

| Tool | TV doc | Ours | Status | Gaps | Sev | Pri | Cx | Accept when |
|---|---|---|---|---|---|---|---|---|
| Text | 43000516983 | :292, colour and size | Partial: bold, italic, background, border, wrap | G1 G4 G5 | Med | P2 | S | |
| Note | 43000737571 | :295, always shown as a bubble | Partial (page documents colour and text style only) | G1 G4 | Low | P3 | S | |
| Price note | 43000791741 | :298, **1 point, label at a fixed offset** | **Mismatch**: TradingView places it with **2 points** (the price, then where the label sits); label text, background, border and connecting-line colours | placement; G1 G4 | Med | P2 | S | the label can be dragged away from the price point and stays there |
| Pin | 43000791743 | :301, note always shown | **Mismatch**: TradingView **hides the note until the pin is clicked**; text background and border | reveal on click; G1 G4 | Low | P2 | S | |
| Table | 43000744162 | :307, "cell \| cell" per line of text, 90 px columns | Partial: **add/remove rows and columns, resize columns and rows by dragging, type in cells, anchor to the screen**, alignment, background | editor; screen anchor; G1 | Med | P3 | M | |
| Callout | 43000516978 | :315, 2 points | Partial: bold, italic, border style, wrap | G1 G4 | Low | P3 | S | |
| Comment | 43000516981 | :318 | Partial: background and border colours | G1 G4 G5 | Low | P3 | S | |
| Price label | 43000518083 | :321, the price | Partial: separate text, background and border colours | G1 G4 G5 | Low | P3 | S | |
| Signpost | 43000791744 | :328, **1 point, fixed 40 px stem upward** | **Mismatch**: TradingView places it in **2 clicks** (the anchor, then the label distance), **up or down**, with an **optional emoji at the anchor** | placement; emoji; G1 G4 | Low | P3 | S | |
| Flag mark | 43000518085 | :331 | Match (TradingView: fixed size, colour can change) | G1 G8 | Low | P3 | S | |
| Image | 43000632957 | :336, upload (PNG, JPEG, WebP, GIF) to MinIO, two corners | Partial: **paste (Ctrl+V) and drag-and-drop onto the chart**, transparency, rename, resize from a corner (ours resizes by its two points) | paste/drop; transparency | Low | P3 | S | |
| Idea (private) | (replaces 43000662394) | :345 | By decision (TradingView's tool pastes an X post or a published idea) | none | none | none | none | |
| Emoji and icons | index only | :350, 24 emoji, size | Partial: TradingView names "Icons" without a help page | none | Low | P3 | none | |

## 6. Cursors and global controls

| Control | TradingView (index page unless noted) | Ours | Status | Gap / approach | Sev | Pri |
|---|---|---|---|---|---|---|
| Cross | default cursor | crosshair lines | Match | none | none | none |
| Dot | "similar to the cross" | dot cursor, crosshair hidden | Match | none | none | none |
| Arrow | classic arrow without crosshair | arrow, crosshair hidden | Match | none | none | none |
| Demonstration | for video and live sessions | click ripples | Match | none | none | none |
| **Magic** | "for adding some wizardly glamour"; nothing more documented | none | **Missing** | Add a cursor that leaves a short fading sparkle trail (purely visual, like Demonstration). **Verify** the look hands-on | Low | P3 |
| Eraser | removes what is clicked | removes the clicked unlocked drawing | Match | none | none | none |
| Measure | measure distance between bars, both ways, with price change | rail button opens the three measurers | Match | none | none | none |
| Zoom in | magnify an area | drag a box to zoom; Zoom out button | Match | none | none | none |
| Strong magnet | glues to open, high, low, close | always the nearest of O/H/L/C | Match | none | none | none |
| Weak magnet | allows a distance from the price | snaps within 14 px | Match | none | none | none |
| Snap to indicators | overlay indicator values become anchor points | snaps to indicator line values at the candle | Match on the price pane; in indicator panes it waits on G15 | none | none | none |
| Keep drawing | successive drawings | "Stay in drawing mode" | Match | none | none | none |
| Lock all drawings | prevents accidental moves; Ctrl+Z undoes | lock drawings / indicators / all; undo and redo | Match | none | none | none |
| Hide | drawings, indicators, positions and orders, all | drawings, indicators, positions (long/short drawings), all | Match (we have no broker orders, by rule) | none | none | none |
| Remove | drawings, indicators, both | the same, plus "also remove locked" | Match | none | none | none |
| **Sync drawings** | off / in the layout / globally (layouts guide 43000746975, sync article 43000692404) | always shared by every chart of the stock (effectively global) | **Partial** | G14 | Med | P2 |
| Clone | Ctrl/⌘-drag, also several selected drawings (43000537251) | none | **Missing** | G11 | Med | P2 |
| Copy / paste | Ctrl+C / Ctrl+V, right-click menu | none | **Missing** | G11 | Med | P2 |
| Templates | save from the floating toolbar; apply to several of the same type (43000677801) | none | **Missing** | G13 | Med | P2 |
| Visibility on intervals | Visibility tab, quick presets from the right-click menu, several objects at once (43000484410, 43000686263) | "all timeframes" or "this one only" | **Partial** | G9 | Med | P2 |
| Object tree | list, show/hide, lock, delete, order; grouping | list, show/hide, lock, delete, order | Partial | G17 | Low | P3 |
| Drawings in indicator panes | drawings apply "within separate indicator panels" (index page; layouts article 43000692404) | price pane only | **Missing** | G15 | High | P2 |

## 7. The five items you asked about specifically

### 7.1 Drawings in indicator panes (G15)
- **Today:**
  - `DrawingsPrimitive` attaches to the price series only.
  - `useDrawings` turns pointer positions into price through the price series (`inPane` = pane 0).
  - A drawing's points are a time and a **price**.
- **TradingView:** drawings can be placed in indicator panes; a trendline on RSI is its own example.
- **What it takes:**
  1. **Saving a drawing to a pane:** add `style.pane = {indicator id, its inputs}` (in the style JSON, no schema
     change), and read `p` as the indicator's value, not a price. The indicator's id and inputs are used rather than
     the chart's spec key, because spec keys change when an indicator is re-added.
  2. **A primitive per indicator pane:** attach one to the first series of each own-pane indicator, with a mapper
     from that series' `priceToCoordinate`. Re-attach after every indicator refresh: `useIndicatorLayer` rebuilds
     the series each time.
  3. **Pointer routing:** find the pane under the pointer (`chart.panes()` heights), hit-test drawings in that pane,
     and snap to that indicator's lines.
  4. **Orphans:** removing the indicator hides its drawings, and they return when it is added again with the same
     inputs. TradingView doesn't document this case, so it needs your decision.
  5. **Alerts on a pane drawing** (e.g. RSI crossing a trendline) are a separate later step.
- **Complexity:** XL. It's the most structural change in this audit, but it doesn't need a database change.

### 7.2 Drawing templates (G13)
- **Where to store them:** the per-user `chart_user_settings` JSON (already in place, W1) as
  `{drawing_templates: {kind: [{name, style, text?}]}}`. No new table.
- **Interface:** "Templates" in the settings dialog and the floating toolbar: save as, apply, set as the default
  for new drawings of that kind, and apply to every selected drawing of the same kind (needs G12).
- **Accept when:** a saved template applied to a new trendline gives an identical `style`; "set as default" is
  used by the next new trendline.

### 7.3 Copy, paste and duplicate (G11)
- **Clone:** Ctrl/⌘-drag a selected drawing (or several) makes a copy at the drop point, with a new id, the same
  style, and version 0.
- **Copy and paste:**
  - Ctrl/⌘+C puts the selected drawings on an in-app clipboard. The browser clipboard isn't needed; the in-app one
    also works between charts of the layout.
  - Ctrl/⌘+V pastes them at the same times and prices. Pasting onto another stock is allowed: the points keep their
    time and price, and TradingView doesn't document anything else.
  - Both are also in the right-click menu and the floating toolbar.
- **Undo:** each paste or clone is one undo step.
- **Accept when:** the clone's points are offset by exactly the drag; undo removes the clone only.

### 7.4 Per-timeframe visibility (G9)
- **Today:** `tf_scope` is `"all"` or one timeframe.
- **TradingView:** a Visibility tab with ranges per unit (minutes, hours, days, weeks, months), quick presets
  ("current interval and above", "current interval only" and so on), and setting it for several drawings at once.
- **Approach, no schema change:**
  - Keep `tf_scope` for the two current choices.
  - Add `style.visibility = {m: [5, 240] | null, H: [1, 4] | null, D: [1, 1] | null, W: bool, M: bool}`. Our
    finest step is 5 minutes, so the minutes range starts at 5.
  - One function decides "visible on this timeframe", used by the chart, the object tree, hit-testing and the
    eraser. Today these filter `tf_scope` in four places in `useDrawings.ts` and once in `ObjectTree`.
- **Accept when:** a drawing set to 1H–4H shows on 1H, 2H and 4H, and not on 30M or 1D, in the chart and the
  object tree.

### 7.5 Drawing sync choice (G14)
- **Today:** drawings belong to the user and the stock, so every chart of that stock, in every layout, shows them.
  That is TradingView's "global" mode, and it can't be turned off.
- **TradingView:** off (this chart only), in the layout, or global. Off is the per-chart default; in TradingView,
  drawings always belong to a symbol.
- **Approach:**
  - Add `style.sync = {mode: "global" | "layout" | "chart", layout?: name, cell?: index}`. The default "global"
    keeps today's behaviour for every existing drawing.
  - The chart filters by mode.
  - A sync button on the rail sets the mode for new drawings.
  - No new column is needed. A column would only be cleaner if you later wanted to query drawings by layout on the
    server.
- **Accept when:** a "chart only" drawing on chart 1 of a two-chart layout doesn't show on chart 2 of the same
  stock; "global" shows on both and in another layout.

## 8. Storage and architecture notes

- **No redesign is needed.** Every gap fits in `chart_drawings.style` (JSON) and `text`, plus
  `chart_user_settings` for templates.
- **One clean-up, done the backward-compatible way:** level lists live in `text` today, as comma-separated numbers
  (Fib channel, time zone, speed fan, circles, arcs, wedge, pitchfan, Gann box). The levels editor (G7) should move
  them to `style.levels = [{v, on, color, opacity}]`. Reading falls back to `text`, so existing drawings keep their
  levels.
- **Backend:** `store.save_drawing` stores `style` as given. Add a size cap (e.g. 16 KB) and a check that it's a
  dict, so the larger settings can't grow without limit. That's the only backend change before G15.

## 9. Roadmap (each phase needs your approval; each is one commit)

| Phase | Scope | Depends on | Files | Tests and acceptance | Cx |
|---|---|---|---|---|---|
| **D0 Hands-on checks** | Settle every "Verify" item: Schiff and Inside pitchfork origins, Disjoint channel, Fib wedge points, Fib circles centre, Sector, Sine line, Elliott wave degrees, Head and shoulders points, Anchored VWAP bands, default level lists, rows and value area. The TradingView Desktop connection (`tradingview` MCP) can place each tool and read its properties, **if you launch TradingView Desktop**. Otherwise you check them in the browser from a list I give you | none | this document only | each Verify item gets a recorded answer | S |
| **D1 Test harness** | Geometry tests for every tool's `geom`/`render` inputs, run with Node through the existing esbuild (no new dependency), or Vitest if you approve a dev dependency; plus a committed Playwright smoke that places, edits and reloads each tool | none | new `frontend/scripts/test-drawings.mjs` (or Vitest), `backend/scripts/chart_drawing_smoke.py` | 87 tools place and reload; geometry snapshots stable | M |
| **D2 Settings dialog framework** | G1 with Style, Text, Coordinates and Visibility tabs; schema-driven per tool; double-click, toolbar and right-click open it; G2, G4, G5, G6 and G8 as shared controls; `style` size cap | D1 | new `drawings/settings/*`, `DrawingBar.tsx`, `tools.ts` (per-tool settings schema), `store.py` | every tool opens its dialog; each control changes the drawing and survives reload | L |
| **D3 Correctness fixes** | the Mismatch rows: polyline closing, Esc finishes path and polyline, price note 2 points, pin reveal, signpost, Cypher C ratio, plus the D0 results (pitchfork origins, disjoint, wedge, sector, sine) | D0, D1 | `tools.ts`, `useDrawings.ts` | each fix has a geometry test | M |
| **D4 Line family parity** | G3 stats, text on lines, axis price/time labels, trend angle entry, vertical line through all panes, info line options; Shift 45° and square (G10) | D2 | `tools.ts`, `useDrawings.ts`, `DrawingsPrimitive.ts` | stats equal hand calculations | M |
| **D5 Levels editor** | G7 shared editor; Fib retracement and extension become editable; reverse; prices and % labels; label position; background between levels; pitchfork level sets and the variant switch; migration from `text` | D2 | `drawings/settings/Levels.tsx`, `tools.ts` | level prices equal the formula; old drawings keep their levels | L |
| **D6 Gann** | separate price/time levels, angles, two backgrounds, reverse; Gann square fans and arcs; ranges and ratio text; Shift ratio | D5 | `tools.ts` | fan angles and corner text checked | M |
| **D7 Regression, positions, forecast** | regression inputs and Pearson's R; position inputs, quantity, P&L, ticks, compact stats; forecast success/failure; bars pattern mirror/flip/mode; ghost feed inputs | D2 | `tools.ts` | regression vs NumPy; quantity and P&L formulas | M |
| **D8 Volume tools** | profiles from 5-minute candles where stored (60 days) else the chart's; rows layout, volume type, value area %, extend right; AVWAP options per D0 | D2, D0 | `tools.ts`, a small backend read for 5-minute bars in a range if needed | total profile volume equals the range's volume | M |
| **D9 Shapes and annotations** | rectangle middle line and extend; text formatting; table editor and screen anchor; image paste, drop and transparency; patterns' label and border settings; Elliott degree per D0 | D2 | `tools.ts`, `DrawingBar.tsx` | per row acceptance in section 5 | L |
| **D10 Clone, copy, multi-select, templates** | G11, G12, G13 | D2 | `useDrawings.ts`, `ObjectTree.tsx`, settings store | section 7.2 and 7.3 acceptance | M |
| **D11 Visibility by interval** | G9 | D2 | `useDrawings.ts`, `ObjectTree.tsx`, `DrawingBar.tsx` | section 7.4 acceptance | M |
| **D12 Sync choice** | G14 | D2 | `useDrawings.ts`, `LeftRail.tsx` | section 7.5 acceptance | M |
| **D13 Drawings in indicator panes** | G15 (section 7.1) | D2, D4 | `useDrawings.ts`, `DrawingsPrimitive.ts`, `useIndicatorLayer.ts` | a trendline on RSI stays on its values through refresh, zoom and reload | XL |
| **D14 Alerts, Magic cursor, object tree, parity review** | G16 (Fib levels, positions, rectangle enter/exit), Magic cursor, G17, a final pass over this document | D5, D7, D13 | `alerts.py`, `useDrawings.ts`, `ObjectTree.tsx` | each alert fires on a simulated feed; every row here reads Match or a recorded decision | M |

**Suggested order:** D0, D1, D2, D3, D5, D4, D10, D11, then D6–D9 as you choose, then D12, D13 and D14.

**Rollback:** every phase is one commit on the branch. Settings live in `style` with backward-compatible reading,
so reverting a commit leaves stored drawings readable. Unknown `style` keys are ignored.

## 10. Decisions for you

**Answered 7 Dec 2026** (details in [DRAWING_D0_D1_PLAN.md](DRAWING_D0_D1_PLAN.md), section 3):
1. Indicator removed: hide its pane drawings and restore them when the same configuration returns.
2. Sync: global by default.
3. Positions: yes, labelled as theoretical and kept apart from broker P&L.
4. Tests: Node with the existing esbuild.
5. D0: manual or through TradingView Desktop.
6. Order: D0, D1, D2, D3, D5, D4, D7, D6, D8, D9, D10, D11, D12, D13 (alone, after the harness is stable), D14.

Next: D0 and D1 only, once their plan is approved. The questions as first asked:

1. **D0:** launch TradingView Desktop so I can check the "Verify" items through the TradingView connection, or
   check them yourself from a list?
2. **D1 test runner:** Node scripts through the existing esbuild (no new dependency), or add Vitest as a dev
   dependency?
3. **Indicator-pane drawings:** when the indicator is removed, hide its drawings until it's added again with the
   same inputs (my suggestion), or delete them?
4. **Sync default for new drawings:** keep today's "every chart of the stock" (global), or TradingView's per-chart
   default?
5. **Position tool inputs** (account size, risk, quantity, P&L) are calculations on a drawing, never orders. Do you
   want them, under that rule?

## 11. Coverage and sources

**Coverage of the registry and the inventory**

| Category | Our tools | Researched | Fully documented by TV | Partly documented by TV | No TV page |
|---|---:|---:|---:|---:|---:|
| Lines | 9 | 9 | 9 | 0 | 0 |
| Channels | 4 | 4 | 4 | 0 | 0 |
| Pitchforks | 4 | 4 | 4 | 0 | 0 |
| Fibonacci (incl. pitchfan) | 11 | 11 | 10 | 1 (spiral) | 0 |
| Gann | 4 | 4 | 4 | 0 | 0 |
| Patterns | 6 | 6 | 5 | 1 (H&S: no settings) | 0 |
| Elliott waves | 5 | 5 | 0 | 5 (one page, no settings) | 0 |
| Cycles | 3 | 3 | 3 | 0 | 0 |
| Forecasting | 6 | 6 | 5 | 1 (positions: no Style tab) | 0 |
| Volume-based | 3 | 3 | 2 | 1 (AVWAP) | 0 |
| Measurers | 3 | 3 | 3 (one page) | 0 | 0 |
| Shapes | 10 | 10 | 8 | 2 (path, arc) | 0 |
| Brushes | 2 | 2 | 1 | 1 (highlighter) | 0 |
| Arrows | 4 | 4 | 3 | 1 (arrow marker) | 0 |
| Text and notes | 10 | 10 | 9 | 1 (note) | 0 |
| Content | 2 | 2 | 1 (image) | 0 | 1 (idea, ours) |
| Emoji | 1 | 1 | 0 | 0 | 1 ("Icons": index only) |
| **Tools total** | **87** | **87** | **71** | **14** | **2** |
| Cursors | 6 (TradingView) | 6 | 0 | 6 (index one-liners) | 0 |
| Utilities | 10 (TradingView) | 10 | 3 (sync, clone, interval visibility via nested pages) | 7 (index one-liners) | 0 |

Totals reconcile: 71 + 14 + 2 = 87 tools; 0 + 6 = 6 cursors; 3 + 7 = 10 utilities.

**Pages that could not be read:** "Anchored text" (`43000516974`, linked from the Text page) returned 404.

**Shared pages:**
- Curve and Double curve share 43000791740.
- Price range, Date range and Date and price range share 43000516996.
- The four pitchforks cross-link and share one settings set.

**Sources** (all `https://www.tradingview.com/support/solutions/<id>/` unless a full link is given):
- **Index:** [Drawing tools available on TradingView](https://in.tradingview.com/support/solutions/43000703396-drawing-tools-available-on-tradingview/).
- **Lines:** Trendline 43000518095, Ray 43000518113, Info line 43000791601, Extended line 43000518131,
  Trend angle 43000791602, Horizontal line 43000518124, Horizontal ray 43000518121, Vertical line 43000518093,
  Crossline 43000477747.
- **Channels:** Parallel channel 43000518117, Regression trend 43000518108, Flat top/bottom 43000791603,
  Disjoint channel 43000791604.
- **Pitchforks:** Pitchfork 43000518141, Inside 43000518146, Schiff 43000518140, Modified Schiff 43000791609.
- **Fibonacci:** Fib retracement 43000518158, Trend-based Fib extension 43000518137, Fib channel 43000791610,
  Fib time zone 43000518155, Fib speed resistance fan 43000518156, Trend-based Fib time 43000518136,
  Fib circles 43000518159, Fib spiral 43000791611, Fib speed resistance arcs 43000518157, Fib wedge 43000518153,
  Pitchfan 43000518143.
- **Gann:** Gann box 43000518152, Gann square fixed 43000791675, Gann square 43000518149, Gann fan 43000518151.
- **Patterns and Elliott waves:** XABCD 43000569909, Cypher 43000791680, Head and shoulders 43000570149,
  ABCD 43000570202, Triangle pattern 43000570208, Three drives 43000570172, Elliott waves 43000653212.
- **Cycles:** Cyclic lines 43000518161, Time cycles 43000791682, Sine line 43000791685.
- **Forecasting:** Long and short position 43000475660, Position forecast 43000517004, Bars pattern 43000517006,
  Ghost feed 43000748168, Sector 43000516995.
- **Volume-based and measurers:** Anchored VWAP 43000669764, Fixed range volume profile 43000707985,
  Anchored volume profile 43000707989, Date and price range 43000516996.
- **Shapes, brushes and arrows:** Rectangle 43000516984, Rotated rectangle 43000791738, Path 43000791739,
  Circle 43000662172, Ellipse 43000516988, Polyline 43000516986, Triangle 43000516814, Arc 43000516989,
  Curve and double curve 43000791740, Brush 43000516987, Highlighter 43000791735, Arrow 43000518134,
  Arrow marker 43000791736, Arrow marks 43000518087.
- **Text, notes and content:** Text 43000516983, Note 43000737571, Price note 43000791741, Pin 43000791743,
  Table 43000744162, Callout 43000516978, Comment 43000516981, Price label 43000518083, Signpost 43000791744,
  Flag mark 43000518085, Image 43000632957, X posts and ideas 43000662394.
- **Nested pages:**
  - [How to clone drawings](https://www.tradingview.com/support/solutions/43000537251-how-to-clone-drawings/)
  - [How to set drawing visibility on different intervals](https://www.tradingview.com/support/solutions/43000484410-how-to-set-drawing-visibility-on-different-intervals/)
  - [How to quickly adjust visibility of a drawing or indicator](https://www.tradingview.com/support/solutions/43000686263-how-to-quickly-adjust-visibility-of-a-drawing-or-indicator/)
  - [How to apply a template to several tools of the same type at once](https://www.tradingview.com/support/solutions/43000677801-how-to-apply-a-template-to-several-tools-of-the-same-type-at-once/)
  - [Layouts, charts, drawings, indicators and their interaction](https://www.tradingview.com/support/solutions/43000692404-layouts-charts-drawings-indicators-and-their-interaction/)
  - [TradingView layouts: a quick guide](https://www.tradingview.com/support/solutions/43000746975-tradingview-layouts-a-quick-guide/)

## 12. D0 and D1 results (7 Dec 2026)

**D0** (hands-on checks): [D0_TRADINGVIEW_VERIFICATION.md](D0_TRADINGVIEW_VERIFICATION.md). Settled as Match:
Schiff and Modified Schiff origins, Fib wedge, Sine line, Path's arrow, XABCD ratios. Confirmed mismatches: Inside
pitchfork, Disjoint channel, Fib circles, Time cycles, Cypher C ratio, Bars pattern. TradingView's defaults for every
level list, regression, Anchored VWAP, the volume profiles and positions are recorded there. Open (low): the list of
Elliott wave degrees and the Magic cursor.

**D1** (safety net) is in place:
- `npm run test:drawings`: 39 unit tests, under a second. They cover the registry, a geometry snapshot of all 87 tools,
  rendering while placed, hit-testing, hand-checked values (U4–U19), coordinates, magnet, drag and visibility.
- 5 new backend cases in `test_chart_drawings_d1.py`.
- `scripts/e2e_drawings.sh`: E1–E10, all passing on the bench. All 87 tools are placed by real clicks and survive a
  reload exactly. Panning with 200 drawings runs at a median 16.6 ms per frame.
- The interaction rules moved unchanged into `drawings/interaction.ts`. The `e2e`-only hook is absent from the
  production bundle and from the export template.

**New findings from D1**, each pinned in a test as `KNOWN-MISMATCH (D3)`:

| # | Finding | Severity | Where pinned |
|---|---|---|---|
| F1 | **FIXED 7 Dec 2026 (`6eb26ca`).** **Points between candles were drawn at the chart's left edge.** Lightweight Charts returns x = 0 for a non-whole logical index, and `makeMapper.toX` passes fractional indexes for any time that isn't a candle of the chart being viewed. Affected: a drawing made on 1D and viewed on 1W or 1M, a 5-minute drawing on 1H, and computed times (Trend-based Fib time levels, cycles, midpoints). New clicks are unaffected (they round to a candle). Fix: interpolate between the whole indexes either side | **High** | U22, geometry snapshot (`trend_fib_time`) |
| F2 | ABCD (2–3 points placed) and Three drives (2–5 points) throw while being placed. The chart swallows the error, so the preview is just incomplete | Low | U3 |
| F3 | A rectangle can be picked only on its outline, not inside its fill | Low (verify in TradingView) | U21 |
| F4 | Fib time zone's hit-testing ignores typed levels and always uses the 11 defaults | Low | U6 |
| F5 | Clearing a Fib levels box (and the null the server then stores) reads as the single level 0, instead of restoring the defaults | Medium | U6, B5 |
| F6 | A selected drawing's floating toolbar stays open when another drawing tool is chosen, and takes the clicks meant for the new drawing | Low | E3 (the test presses Esc first) |

**F1 was fixed on 7 Dec 2026 (`6eb26ca`), ahead of D2, with your approval.** Before that, the recommendation read: F1 should be the first fix in D3. It's small and isolated (`geometry.ts`), but it misplaces every
existing drawing on another timeframe.

## 13. D2 done (7 Dec 2026)

**The settings dialog is in place (G1).** It has Style, Text, Coordinates and Visibility tabs and shows only what each
tool has (`drawings/settings.ts` `sectionsFor`). It opens by double-clicking a drawing, from its floating toolbar, from
the selected-drawing bar or from the object tree. Changes preview on the chart, Ok saves them as one change (one undo
step), and Cancel or Esc restores the drawing.

**Shared settings now available:**
- line opacity, and solid, dashed or dotted (G2);
- arrow ends, middle point, and price labels on the price axis (G2);
- text along a line or inside a rectangle, channel or measure: colour, size, bold, italic, alignment (G4);
- the Text tool's background, border and wrapping;
- a background colour and opacity separate from the line, on all 15 filled tools (G5);
- extend left and right for the line family, channels and rectangles (G6);
- typed coordinates for every point (G8);
- the timeframe scope and hidden flag (interval ranges stay for D11).

**Defaults and storage:**
- New drawings start in TradingView's colours: blue, a purple rectangle, a cyan polyline and so on (D0 V18).
- Existing drawings are untouched; an absent key means the old look, and the geometry snapshot didn't change.
- The backend refuses a style that isn't an object or is larger than 16 KB.

**Tests:** 7 new unit tests (`settings.test.ts`, 46 in all), one backend case, and browser case E11. All 11 browser cases
pass.

**Not in D2 (later phases):**
- the stats on lines and trend angle typed as an angle (D4);
- the level editors (D5);
- per-tool settings such as regression inputs and position inputs (D6–D9);
- interval ranges (D11).

## 14. D3 done (7 Dec 2026)

**Fixed to match TradingView** (D0 record; geometry checked in screenshots against TradingView's demo):
- Inside pitchfork: the median starts at mid(B, C) and runs parallel to mid(A, B) → C, as do the tines.
- Disjoint channel: 3 points; the second line starts at point 1's time, at point 3's price, with the mirrored slope.
  Drawings saved with 4 points keep their two lines.
- Fib circles: centred on the midpoint; level 1 is the ellipse inscribed in the two points' box; 11 default levels.
- Time cycles: semicircles as wide as the interval, on point 1's price, repeated in both directions.
- Cypher: the four ratios TradingView prints (AB/XA, XC/XA, CD/BC, CD/XC).
- Bars pattern: 2 clicks; the copy is placed after the source bars and moved by its handle.
- Elliott waves: no label on the starting point.
- Polyline: closes only when clicked on its first point; double-click, Enter or Esc finish it open. Older polylines stay
  closed.
- Path, polyline and ghost feed: Esc finishes them instead of discarding them.
- Price note: 2 clicks (the price, then the label's place). Signpost: 2 clicks (the anchor, then the label up or down),
  with an optional emoji on the anchor. One-point drawings saved earlier look as before.
- Pin: the note shows only while the pin is selected.

**Small bugs from D1:**
- F2: ABCD and Three drives no longer throw while being placed.
- F3: no change; TradingView also picks a rectangle by its border only (checked in the demo).
- F4: Fib time zone's hit-testing follows the typed levels.
- F5: an emptied levels box restores the defaults.
- F6: picking a drawing tool closes the selected drawing's floating toolbar.

**Tests:** 54 unit tests (8 new in `d3.test.ts`; the KNOWN-MISMATCH pins flipped to TradingView's behaviour) and browser
case E12 (polyline closing, Esc finishing a path, the toolbar closing). All 12 browser cases pass. The geometry snapshot
changed for exactly the 7 reshaped tools.

**Left for later phases:** Sector's third point snapping onto the arc (minor), Head and shoulders badges and fill (D9),
and the list of Elliott wave degrees (open).

## 15. D4 done (7 Dec 2026)

**Stats on lines (G3):**
- The trendline, ray, extended line, info line, arrow and trend angle can show any of price range, % change, change
  in ticks (NSE's ₹0.05 step), bars, date/time range, duration and angle. The trend angle offers TradingView's first
  four.
- Stats show beside the line, or left, centre or right of it. They appear only while the drawing is selected,
  unless "always show" is on.
- The Info line uses the same stats, all on and always shown by default, as TradingView.

**Axis labels:** vertical lines and crosslines put their date on the time axis (on by default; turn off per drawing),
and a crossline its price on the price axis.

**Vertical lines through every pane:** an overlay below the price pane, placed by the same time-to-x conversion and
refreshed on scroll, zoom, resize and pane changes. It can be turned off per drawing.

**Trend angle:** can be typed in degrees (Coordinates tab). The first point and the length stay; the second point
moves.

**Shift while drawing or dragging a point (G10):** line tools snap to 45° steps; rectangles, ellipses, circles and Fib
circles become square or round on screen.

**Tests:** 5 new unit tests (`d4.test.ts`, 59 in all); U8 now reads the shared stats; browser case E13 (stats persist,
the pane line sits on the price-pane line after a scroll, Shift keeps a line level, a typed 30° is 30° on screen). All
13 browser cases pass, and the geometry snapshot is unchanged.

**Interpretation to note:** TradingView's "Distance" stat isn't described on its help pages. Here it is the time
between the two points, which keeps it distinct from the bars count.

## 16. D5 done (7 Dec 2026)
**Level sets (G7, V3, V7)** for the 11 level tools: Fib retracement, trend-based extension, channel, time zone, speed
fan, trend-based time, circles, speed arcs and wedge; the 4 pitchforks; and Pitchfan.
- **Storage:** each level's value, on/off and colour live in the drawing's settings (`style.levels`; the speed fan
  also has `style.timeLevels`). Code: `drawings/levels.ts`.
- **New drawings start with TradingView's defaults:**
  - **Retracement:** 24 levels, with 0, 0.382, 0.5, 0.618 and 1 on.
  - **Extension:** 0 to 1 on.
  - **Channel:** 0 to 4.236 on.
  - **Trend-based time:** 0.5 off.
  - **Circles and arcs:** 11 levels.
  - **Pitchforks and Pitchfan:** 9 sets, with 0.5 and 1 on, a red median and the background on.
- **The Levels tab** in the settings dialog:
  - turn each level on or off, type its value, pick its colour, remove it, or add one;
  - use one colour;
  - background between levels, with opacity;
  - extend left/right (a pitchfork's "extend back");
  - reverse (retracement and extension);
  - show levels, prices, levels as %; label position;
  - a pitchfork's variant (Original, Schiff, Modified Schiff, Inside);
  - the speed fan's separate price and time lists; full circles (arcs) and the grid (speed fan).
- **The selected-drawing bar** no longer shows the comma-separated levels box for these drawings.
- **Drawings made before D5** read as a legacy set: the levels typed then, or the old built-in list, in one colour with
  the old extend and label look. They draw exactly as before, and the geometry snapshot is unchanged. The first change
  in the Levels tab gives such a drawing its own editable levels.

**Tests:** 8 new unit tests (`d5.test.ts`, 67 in all) and browser case E14 (default levels; turning one on, adding
one, background and reverse survive a reload; a pitchfork switches to Schiff). All 14 browser cases pass.

**Not in D5:** the Fib spiral keeps its fixed golden spiral, as TradingView has no level list for it. The Gann tools'
levels, fans and arcs come in D6.

## 17. D7 done (7 Dec 2026)
**Regression trend (V13):**
- **Settings:** upper and lower deviations (2 and −2), each on or off; source (close, open, high, low, hl2, hlc3,
  ohlc4); Pearson's R (on); extend left/right; background between the outer lines.
- **Maths** (`drawings/forecast.ts` `regressionOf`): checked against NumPy's `polyfit`, `std` and `corrcoef` on a
  fixed series. The deviation is the population standard deviation of the residuals.

**Long and short positions (V16):**
- **Inputs:** account size (1,000), lot size (1), risk (25, as % of the account or as an amount), and compact stats.
- **Figures:**
  - quantity = risk amount ÷ (entry − stop), rounded down to whole lots;
  - target and stop each show price, %, ticks (NSE's ₹0.05) and amount;
  - risk/reward ratio;
  - P&L: closed at the level the candles after the entry reached first, otherwise open at the last close.
- **If target and stop fall in the same candle,** the stop is assumed, because the order inside a daily candle isn't
  known.
- **Price labels** for entry, target and stop on the price axis, on by default.
- **The figures are labelled "Theoretical · not an order".** They come from the drawing alone, never from a broker or
  holdings.
- **Difference from TradingView kept:** the drawing still stores entry, target and stop as three points rather than
  tick offsets, so drawings made before D7 stay where they were.

**Forecast:** shows Success once price reaches the target by its date, Failure once the date passes without it, and
Running until then.

**Bars pattern:**
- **Modes:** candles (ours, the default), HL bars, OC bars, and lines on close, open, high, low or HL/2.
- **Mirrored** turns the copy upside down around its first open; **Flipped** reverses the bars' order.

**Ghost feed:** candle size and variance multipliers. The imagined candles are not data.

**Tests:** 6 new unit tests (`d7.test.ts`, 73 in all), and browser case E15 (position inputs and compact persist; the
quantity shows in the dialog; regression deviation and the R switch persist). All 15 browser cases pass, and the
geometry snapshot is unchanged.
