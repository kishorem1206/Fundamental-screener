# D0: TradingView hands-on verification

Date: 7 Dec 2026. Plan: [DRAWING_D0_D1_PLAN.md](DRAWING_D0_D1_PLAN.md), section 1. Audit:
[TRADINGVIEW_DRAWING_PARITY_AUDIT.md](TRADINGVIEW_DRAWING_PARITY_AUDIT.md).

## How it was checked
- **TradingView Desktop 3.3.0** (your account, through the `tradingview` MCP server, chart API):
  - Each tool was created with `createMultipointShape`; its stored points and every default property were read
    with `getProperties`, then the drawing was removed.
  - Your Basic plan allows 30 drawings, so the tools were done in two batches.
  - The chart had no drawings when I started and none when I finished. No layout, alert or setting was changed.
- **TradingView's public Advanced Charts demo** (charting-library.tradingview-widget.com, the same drawing engine,
  no account): each tool's geometry was drawn headless and screenshotted. Screenshots stay in the session scratch
  folder, not in the repo.
- **Point-count rules** come from the API's own errors, e.g. "Wrong points count for disjoint_angle. Required 3".

## Results

| # | Item | TradingView (observed) | Ours | Verdict | Phase |
|---|---|---|---|---|---|
| V1 | Schiff pitchfork origin | point A's time, halfway between A and B in price (the help page's "half horizontal too" is wrong) | the same | **Match** | none |
| V2 | Inside pitchfork origin | the midpoint of A and B; lines run parallel to origin → C; median through the middle of B and C | origin = midpoint of A and C, aimed at the middle of B and C | **Mismatch** | D3 |
| V2b | Modified Schiff origin | the midpoint of A and B, aimed at the middle of B and C | the same | **Match** | none |
| V3 | Pitchfork level sets (all four variants and Pitchfan) | 9 sets: 0.25, 0.382, **0.5 on**, 0.618, 0.75, **1 on**, 1.5, 1.75, 2. Median red, line width 2, background on (80% transparent), extend off | median and tines only (= the 1.0 set); no 0.5 set | Partial | D5 |
| V4 | Disjoint channel | **3 points** (the API refuses 4). The second line starts at point 1's time, at the price set by point 3, with the **mirror-image slope** of the first (a symmetric wedge). The help page's "parallel" is wrong | 4 free points, two independent lines | **Mismatch** | D3 |
| V5 | Fib wedge | 3 points: centre, edge 1, edge 2; level 1 radius = centre to edge 1 (the help page's "two points" is wrong) | the same | **Match** (geometry) | none |
| V6 | Fib circles | centred on the **midpoint** of the two points; the 1.0 level is the ellipse **inscribed in the box** the two points span (half the box's width and height as radii; corrected 7 Dec 2026, it doesn't pass through the points). Levels 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618, 2.618, 3.618, 4.236, 4.618, all on | centred on point 1, radius = its distance to point 2 in pixels; 8 levels, up to 2.618 | **Mismatch** | D3, D5 |
| V7 | Default levels | **Fib retracement:** 24 levels; on are 0, 0.382, 0.5, 0.618, 1 (**0.236 and 0.786 are off**); off are 0.236, 0.786, 1.618, 2.618, 3.618, 4.236, 1.272, 1.414, 2.272, 2.414, 2, 3, 3.272, 3.414, 4, 4.272, 4.414, 4.618, 4.764. Prices and levels shown, labels right, background off. **Trend-based extension:** the same 24, with 0 to 1 on (incl. 0.236 and 0.786). **Fib channel:** 0 to 4.236 on (11). **Time zone:** 0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89. **Speed fan:** price and time lists each 0, 0.25, 0.382, 0.5, 0.618, 0.75, 1. **Trend-based Fib time:** 0, 0.382, 0.618, 1, 1.382, 1.618, 2, 2.382, 2.618, 3 on (0.5 off). **Speed arcs:** the 11 Fib circles levels; full circles off. **Wedge:** 0.236 to 1 on; 1.618 and up off. **Gann box:** price and time levels each 0, 0.25, 0.382, 0.5, 0.618, 0.75, 1; angles off; two backgrounds on. **Gann square / square fixed:** levels 0–5; fans 2x1, 1x1, 1x2 on (8x1, 5x1, 4x1, 3x1, 1x3, 1x4, 1x5, 1x8 off); arcs 1x0, 1x1, 1.5x0, 2x0, 2x1, 3x0, 3x1, 4x0, 4x1, 5x0, 5x1 all on. **Gann fan:** 9 lines, all on | various fixed lists | Partial | D5, D6 |
| V8 | Sector | 3 points; wedge from point 1 between the rays to points 2 and 3, radius = point 1 to point 2; point 3 is **moved onto the arc**; point 2 is **not** forced level (the help page is wrong); two-colour gradient fill | same wedge; point 3 stays where clicked | Match (geometry), minor handle difference | D3 (low) |
| V9 | Sine line | drawn across the whole chart in both directions | the same | **Match** | none |
| V10 | Time cycles | true semicircles of diameter = the interval, sitting on point 1's price, repeating **in both directions** across the chart, filled (50% transparent) | flattened half-ellipses, forward only | **Mismatch** (minor) | D3 |
| V11 | Elliott waves | a wave-degree setting (default 7, labels "(1)…(5)"); no label at the starting point. **The list of degrees can't be read through the API**: open, low | prints "0" at the start; no degree | Partial | D9 |
| V12 | Head and shoulders | 7 points; "Left Shoulder", "Head", "Right Shoulder" badges; dotted neckline through the two troughs; shoulders and head shaded (85% transparent) | 7 points and neckline; no badges or fill | Partial | D9 |
| V13 | Regression trend | upper deviation 2, lower −2, both on, source close; **Pearson's R on**; extend off; width 1 | fixed ±2 on close; no R | Partial | D7 |
| V14 | Anchored VWAP | source hlc3; band mode "Standard Deviation"; multipliers 1, 2, 3, **band 1 on**, bands 2 and 3 off | VWAP line only | Partial | D8 |
| V15 | Volume profiles (fixed range and anchored) | 24 rows ("Number Of Rows"), value area 70%, volume "Up/Down", extend right off; developing POC/VA available (off) | 24 rows and 70% (match); total volume only | Partial | D8 |
| V16 | Long/short position | stores entry and right edge; stop and target as tick offsets (equal by default, so 1:1); account size 1,000, lot 1, risk 25 (% mode), quantity computed; stats blocks: target and stop price/%/ticks/amount, P&L, open/closed P&L, quantity, risk/reward; compact off; price labels on | +3% / −1.5% (2:1), 20 bars; price, % and risk/reward only | Partial | D7 |
| V17 | Cypher ratios | 4 labels: on X–B **AB/XA**; on A–C **XC/XA** (C as an extension of XA); on B–D **CD/BC**; on X–D **CD/XC** | AB/XA; **AC/XA** (wrong); CD/XC on B–D; no CD/BC | **Mismatch** | D3 |
| V17b | XABCD ratios | AB/XA, BC/AB, CD/BC, AD/XA | the same | **Match** | none |
| V18 | Default colours | most tools blue `#2962FF` (lines, info line, trend angle, text, notes, price label, path, measures); rectangle purple `#9c27b0`; polyline cyan; pitchfork median red; patterns blue with 85% fill; the trendline opened teal (TradingView reuses the last style used) | gold `#f5b942` for everything | Partial | D2 |
| V19 | Magic cursor | **not observable through the API**: open, low | none | Open | D14 |
| V20 | Path | arrow at the end by default (`rightEnd = 1`) | arrowhead at the end | **Match** | none |
| extra | Bars pattern | **2 points** (the source bars); the copy appears over them and is dragged away | 3 points (source range + destination) | **Mismatch** (placement) | D3 |
| extra | Info line | every stat on and "always show" on by default | always shown | Match | none |
| extra | Date and price range | volume shown by default, with bars, date/time, price, % and ticks | no volume | Partial | D9 |
| extra | Parallel channel | levels −0.25, 0, 0.25, **0.5 (on)**, 0.75, 1, 1.25; the middle line shows by default | no middle line | Partial | D2/D9 |
| extra | Text | background, border and word wrap off by default; a screen-anchored option exists | | Partial | D9 |
| extra | Table | 3×3 by default, white, column width 120, a screen-anchored option exists | | Partial | D9 |

## Changes to the audit
- **Settled as Match** (no work): Schiff and Modified Schiff origins, Fib wedge, Sine line, Path's arrow, XABCD
  ratios.
- **Confirmed mismatches for D3:** Inside pitchfork origin, Disjoint channel (3 points, mirrored slope), Fib
  circles (midpoint centre, through both points), Time cycles (semicircles, both directions), Cypher C ratio and the
  missing CD/BC, Bars pattern (2 points). These join the ones the help pages already showed: polyline closing,
  Esc finishing path and polyline, Price note (2 points), Pin reveal, Signpost.
- **Defaults for D5–D8** are in V3, V7 and V13–V16.
- **F3 checked 7 Dec 2026** (demo): clicking inside a filled rectangle selects the candles, not the rectangle. TradingView also picks a rectangle by its border only, so ours matches.
- **Still open:** V11 (the list of Elliott degrees) and V19 (Magic cursor). Both are low; they need the settings
  dialog or a look at the cursor by eye.
