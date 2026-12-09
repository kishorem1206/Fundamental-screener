# Reference deep analysis: Mindful Finance Chart Studio (13 saves, TCS)

## Conventions

**Reference IDs.** Each save is cited by its save time, e.g. **[03:58]**. The inventory is in `REFERENCE_PAGE_INVENTORY.md`.

**Columns in the metric tables:**
- **Type:** R = raw (as reported), D = derived, S = score, Ra = ratio, I = interpretation or label.
- **Where:** the saves hold no application code, so "server" means the value arrives already rendered.
  - It is marked *inferred* unless the page states where it was worked out.
  - User-configurable items are marked **C**.

**Formulas** are quoted from the page's own tooltip or footnote wherever one exists; those are marked **(stated)**. Formulas I worked out from the numbers on the page are marked **(derived, checked)**. Anything else is marked **unverifiable**.

## 0. The shared chart screen (all saves)

**Purpose.** A charting terminal with research beside the chart. The trader reads price, then opens the side panel for fundamentals, a trade plan, derivatives or watchlists without leaving the chart.

**Layout:**
- **Top:** a scrolling index strip.
- **Below it:** a tool bar, and a chart bar with timeframes, drawing set, chart type, strategies, indicators and More.
- **Left:** the drawing rail.
- **Centre:** the chart.
- **Bottom:** an action bar (Script editor, Strategy lab, Stock analysis, Plan trade).
- **Right:** an icon strip that opens a resizable side panel. Each panel has a "make the panel wider" button.

**Interactions** (seen as controls; their behaviour is unverifiable unless noted):
- timeframe buttons 5m, 15m, 1H, D, W;
- the data source: Shared, Broker, Kite or Dhan;
- panes 1–8, saved layouts and draft save;
- named drawing sets;
- screen grab (select, annotate, share);
- install as an app, light mode, full screen;
- the page-feedback rating, and "Chat with the community, 5 unread";
- the context strip toggle.

**Chart (daily):**
- **Legend:** O/H/L/C, change and % change, in a monospace font.
- **Last price:** a green tag on the axis, with a dotted price line.
- **Watermark:** a faint diagonal "Kishore M · #7 · 07 Dec, 19:0x" (a per-user stamp).
- **Not on the chart:** volume and indicators (Indicators 0).

## 1. [03:26] Fundamentals ▸ Snapshot

**Purpose.** A one-screen overview of what the company is worth, how it trades and how every screening method in the app reads it today.

**Workflow:**
1. Valuation and returns tiles.
2. Where today's price sits in its 52-week range.
3. What each screener says.
4. Where the stock ranks in the market.
5. Its returns against the Nifty.
6. The business model ratios.
7. Moat, peers, ten-year financials and ownership.

**Decisions it supports:** whether to look closer, and which screener's setup (if any) is live.

### Metrics

| Metric | Value | Measures / formula | Inputs, period | Units | Type | Where |
|---|---|---|---|---|---|---|
| Market cap | ₹9.21 lakh cr | price × shares | latest | ₹ lakh cr | R/D | server (inferred) |
| P/E (TTM) | 17.8x | price ÷ TTM EPS | TTM | x | Ra | server |
| Normalised P/E | 17.8x | price ÷ normalized EPS; normalized profit strips one-off other income (stated at [03:58]) | TTM | x | Ra | server |
| P/B | 7.74x | price ÷ book value per share | latest | x | Ra | server |
| EV/EBITDA | 12.1x | enterprise value ÷ EBITDA | TTM | x | Ra | server |
| ROE | 49.0% | PAT ÷ average equity (FY26; matches the DuPont table at [04:20]) | FY26 | % | Ra | server |
| ROCE | 63.0% | Screener-reported ROCE | FY26 | % | R | Screener |
| Debt / equity | 0.10x | borrowings ÷ net worth | latest | x | Ra | server |
| Dividend yield | 1.90% | DPS ÷ price | TTM | % | Ra | server |
| Beta | 0.07 | unverifiable (the Research tab shows a weekly 2-year beta of **0.99**: inconsistent) | — | — | D | server |
| Promoter holding | 71.8% | shareholding filing | latest quarter | % | R | NSE/Screener |
| 52-week range | 1,972–3,204; −16.8% from high | (price − high) ÷ high | 52 weeks | ₹, % | D | server; drawn as a range bar with a marker |
| Screener scorecard | 1 setup · 4 watch · 7 no | count of method states | today's stored scans | count | S | server |
| Minervini VCP | Not ready, 6/9 | checklist: market uptrend, Stage 2, RS ≥ 70, VCP base, higher lows, volume drying, tight final contraction, within 5% of pivot, risk acceptable | daily | checks | S | server |
| Qullamaggie breakout | 5-star setup, 8/11 | checklist of 11 (prior move, MAs, 50-day, MAs stacked, higher lows, range tightening, volume drying, narrow trigger bar, RS, pivot, market) | daily | checks | S | server |
| Livermore pivot | Near setup, 5/8 | 8 checks (market, group, pattern family, higher lows, volume, pivot, risk, no danger signal) | daily | checks | S | server |
| Blueprint swing | No setup, 2/10 | 10 checks (cycle phase 2, sector leader, RS line high, base, key MA, entry candle, quiet volume, strong close, tight risk, catalyst) | daily | checks | S | server |
| Zanger momentum | Pivot developing, 48/100 | 7 parts (fundamentals, RS, base quality, volume, trend MAs, entry efficiency, market group) | daily | 0–100 | S | server |
| Kell price cycle | Reclaim attempt | 9 checks (market > 20/21 EMA, RS, earnings/sales, setup clarity, tightness, volume, distance from 10 EMA, breakout, stop tightness) | daily | state | S | server |
| Harris pullback | No setup | 6 checks (leader, market, orderly pullback, support, demand, risk/reward) | daily | state | S | server |
| Elliott wave | No reading | confirmed swing count; wave-3/5 setups (stated) | daily | state | S | server |
| Multibagger Lab | Cheap watch, 4/7 | 7 gates (see §9) | weekly | checks | S | server |
| Cross-sectional momentum | Weak, 27/99 | "12-1 month return rank across the market" (stated) | 12 months, skipping the last | percentile | S | server |
| Residual momentum | Average, 41/99 | "return unexplained by market and sector beta" (stated) | unverifiable window | percentile | S | server |
| Volatility-adjusted momentum | Weak, 31/99 | "return per unit of volatility" (stated) | unverifiable | percentile | S | server |
| Market percentiles | Momentum 30, Fundamentals 98, Technicals 71, RS Rating 61 | rank vs the whole market (100 = best); Fundamentals = 80% quality + 20% value (stated) | today | 0–100 | S | server |
| Price performance vs Nifty 50 | 1M +9.4/+8.2 (+1.2 pts) … 3Y −17.2/+35.3 (−52.5 pts) | stock %, index %, difference in points | 1M, 3M, 6M, 1Y, 3Y | %, pts | D | server |
| Sharia screen | compliant | unverifiable (rules not shown) | — | flag | I | server |
| Key-ratio card (5) | see §3 | — | — | — | — | — |
| Latest results | OPM 26%, revenue YoY 11% | Sep-26 quarter | quarter | % | R/D | server |
| Moat | Wide moat evidence, 8/8 | 7 tests, the first counting double (see §2) | 10 years | score | S | server |
| Competitors | INFY 89, HCLTECH 85, WIPRO 77, TECHM 76 | peers by size, with their fundamental scores | — | score | S | server |
| Sales CAGR | 5y 10.2%, 3y 5.8% | (end ÷ start)^(1/n) − 1 | FY | % | D | server |
| Profit CAGR | 5y 8.7%, 3y 5.3% | same | FY | % | D | server |
| ROCE | 63.0%; 3-year average 64.0% | Screener ROCE | FY | % | R/D | server |
| Operating margin | 27.0%; +0.7 pts vs 3y | OPM; difference vs the 3-year mean | FY | %, pts | D | server |
| Ownership | 12 quarters; Promoters 71.8% (0.0 pts 1y), FIIs 9.0% (−1.3), DIIs 13.6% (+0.9), Public in each tooltip | quarterly shareholding | 12 quarters | %, pts | R/D | server |

### Charts
1. **52-week range bar.** A gradient bar with a price marker; the ends are labelled with the low and high.
2. **Screener scorecard.** A segmented progress bar (setup, watch, no) and one card per method. Each card has a status chip, an n/N progress bar and a row of tick squares (green/grey); each tick's tooltip carries the criterion.
3. **Financial snapshot.** Ten years of revenue and net profit as paired columns (FY17–FY26), in ₹ cr.
4. **Ownership.** 12 quarterly stacked bars (Promoters, FIIs, DIIs, Public). Each bar's tooltip carries all four values.
5. **Key-ratio cards.** Each has a trend sparkline with a per-year tooltip and a coloured ↑/↓ change label, captioned "change, not a quality rating".

### Tables
- **Price performance:** Period, Stock, Index, Relative. Five rows, no sorting.

### Interactions
- Clicking a method card opens that screener (stated).
- Clicking a competitor chip compares it with TCS ("Compare with top 5 →").
- "Full business brief →" and "All ratios & peers →" go to other tabs.
- "Open the full stock page ↗".

### Design
- **Tiles:** a 2-column grid with uppercase labels and mono values.
- **Cards:** pill chips for states, coloured green (setup), amber (watch) and grey (no).
- **Restraint:** lots of information with little decoration.

## 2. [03:53] Fundamentals ▸ Business

**Purpose.** Explains what the business is, what drives it, which segment earns the money, how it grows (organic or acquired), how cyclical it is, and its moat. Everything is traced to a source.

**Workflow:** identity → products → industry operating metrics → management's own words → events → segment economics → acquisitions → goodwill → exposure → cycle → value chain → strategy → moat → management → competitors → known gaps.

| Metric | Value | Measures / formula | Inputs, period | Type | Notes |
|---|---|---|---|---|---|
| Employees | 5,84,519 | company profile | latest | R | |
| Industry lens: 4 of 4 operating metrics found | — | industry-specific KPI list for IT services | filings | I | |
| Deal wins (TCV) | US$9.6 bn | a sentence from filings, with a "Source sentence" button | 2026-10-14 | R | "Future revenue" |
| Constant-currency growth | 0.5% | from filings | 2026-10-14 | R | "Real growth ex-currency" |
| Headcount | **56 people** | from filings | 2026-11-17 | R | **Extraction error** (TCS has about 5.8 lakh people) |
| Attrition | 13.3% | from filings | 2026-10-08 | R | "Wage pressure" |
| Management quotes | 6 quotes | sentences with date and source | 2026-11 | R | AI-assisted (claude-haiku-5-5) on 15/11/2026; 18 documents read |
| Operating events | 12 items, 2 years | classified announcements (Acquisitions, Deal wins) | 24 months | I | |
| Segment economics: profit engine, fastest growing, uses the most capital | —; Others +22%; — | segment share of revenue, profit and assets | TTM vs prior TTM | D | |
| Segment table | per segment: Revenue, PBIT, Margin (with "was"), Growth, Segment assets, PBIT/assets, Profit trend, Read | PBIT ÷ revenue; TTM vs prior TTM, otherwise the latest quarter vs the same quarter last year (stated) | Ind-AS 108 note in NSE quarterly XBRL | R/D | Segment assets show ₹0 (not filed); flags "Margin improving / falling", "Fastest growing" |
| Acquisitions & exits | 1 acquired; 1 merger/scheme; 0 exits; "growth is mainly organic" | count of NSE announcements | 2025–2026 | D/I | |
| Goodwill | ₹8,463 cr | results XBRL | 2026-09-30 | R | |
| Goodwill + intangibles | 17.6% of equity | (goodwill + other intangibles) ÷ equity (derived, checked: (8,463 + 12,516) ÷ about 1,19,000) | latest | Ra | |
| Change since first filing | ₹6,631 cr | goodwill now − first | since 2024-03-31 | D | "Some acquired goodwill, small next to equity" |
| Exports / currency | "No export … looks domestic-facing" | text search of sources | — | I | **Wrong for TCS**, which exports almost all of its revenue |
| Commodity sensitivity | "Coal & gas input fuel cost pass-through varies" | generic industry mapping (stated, not company disclosure) | — | I | **Not meaningful** for IT services |
| Brand strength | median OPM 27.0%, ±0.8 pts | median and year-to-year spread of OPM | 12 years | D/I | |
| Cycle | Defensive / steady | revenue down-years 0/11; growth swing ±6 pts; OPM range 26–28%; profit drops >10% in 0/11 (stated method) | 12 years | D/I | |
| Operating margin now | 26.5% | trailing 4 quarters | TTM | D | |
| Long-run median | 27.0% | median over 12 years | 12 FY | D | |
| Position in range | 33rd percentile, "mid-range" | percentile of TTM OPM within its own history | 12 FY | D | |
| Trend-switch signals | OPM below last year for 2 quarters; segment margin moves | rules (stated) | quarters | I | |
| Value chain | named customer/partner links (EVERESTIND, INDIANB, CDSL) | companies its own filings mention, classified by the surrounding words (stated); industry links = the ecosystem, not contracts | filings | I | EVERESTIND is a false match (Everest Group the analyst firm vs Everest Industries) |
| Strategy & outlook | none found | — | — | I | Shows Screener's "Revenue Breakup (Q2 FY27)" key points instead |
| Moat tests | 7 tests, all Pass, 8/8 | ROCE ≥ 15% in 10/10 years (median 52%) counts double; worst-year ROCE 39%; OPM 27% ± 0.6 pp; 5-year OPM vs industry median 18% (41 peers); revenue 10%/yr with ROCE 61%; FCF 94% of profit over 5 years; #1 of 43 by market cap (top 5 passes) | 10 years | S | |
| Management | MD & CEO, COO, CFO, CTO | company profile | latest | R | |
| Competitors | 6 rows: Company, Rank in industry, Size, Market cap, Fund. score, Verdict, Norm. P/E, Compare | peers = the industry's largest plus the closest in size (stated) | today | S | |
| What these sources can't tell you | brand valuations, market share, geographic split | — | — | I | An honest statement of limits |

### Charts
- **Segment mix:** three side-by-side 100% bars (Revenue, Profit (PBIT), Assets) per segment, with tooltips.
- **Goodwill:** 6 half-yearly stacked bars (goodwill, other intangibles), with tooltips.
- **Cycle:** 12 operating-margin bars by year.
- **Value chain:** a box diagram of named links (SVG).

### Tables
- **Segments:** 9 columns, with inline flags.
- **Acquisitions:** a dated list.
- **Competitors:** a Compare button on each row.

### Interactions
- "Source sentence" buttons reveal the quoted sentence.
- Source links (↗) to NSE, BSE and the company site.
- "Show the full source text".
- Compare buttons.

## 3. [03:58] Fundamentals ▸ Fundamentals

**Purpose.** The scored fundamental view: business-model ratios against peers, then the house fundamental score and how it was built, earnings normalization, Piotroski, valuation models, standardized statements and growth checks.

### 3a. Key ratios by business model (also on [03:26] and [04:02])
- **Business model:** "IT consulting & services: People-based contracts, utilisation, receivables and cash conversion determine returns". 53 peer candidates; the mapping is labelled "Provisional mapping · FY 2026 · consolidated".

| Ratio | TCS | Industry median | P25–P75 | Comparable n | Trend (2015–26) | Formula (stated) |
|---|---|---|---|---|---|---|
| Reported OPM ("Key here") | 27.00% | 18% | 8%–20% | 45 | ↑ 1 pp | provider-reported OPM %, kept separate from EBIT and EBITDA margin |
| EBIT margin | 25.03% | 14.2% | 5.97%–17.2% | 45 | ↑ 1.07 pp | operating income ÷ revenue; for Screener, (operating profit − depreciation) ÷ revenue |
| Revenue growth, annual YoY | 4.58% | 12% | 6.65%–23.9% | 44 | ↓ 10.21 pp | latest FY revenue ÷ previous FY − 1 |
| CFO / operating profit | 0.72x | 0.66x | 0.52x–0.85x | 40 | ↓ 0.07x | same-period CFO ÷ positive reported operating profit |
| Reported ROCE | 63.00% | 18% | 12.7%–26.5% | 44 | ↑ 13 pp | provider-reported ROCE, not mixed with the separately calculated average-capital ROCE |
| Receivable days (supporting) | 93.0 | 83 | 62–95 | 44 | ↑ 14 days | provider-reported debtor days |
| Asset turnover (supporting) | 1.57x | 0.94x | 0.68x–1.18x | 44 | ↑ 0.23x | revenue ÷ average total assets |
| P/E (valuation) | 17.85x | — | — | none | — | price ÷ earnings ("no peer data") |

**Rules (stated):**
- "Peer-relative evidence only; no absolute score is assigned. Missing or incomparable metrics are not rated."
- "Only matched period, source and accounting basis enter the benchmark."
- "Ratios that mislead for this business model: Generic OPM. Never mix EBITDA and EBIT margins."

**Peer candidate table:** 53 rows of Company, Period, Source/basis, OPM, EBIT margin, Revenue growth, CFO/OP and ROCE. It includes outliers (63MOONS −133% OPM, GVPTECH −1,391%) that are shown but excluded from the medians.

### 3b. Historical financials
These are the same as [04:05] §5.

### 3c. Fundamental score (user-weighted)
- **Score weights (C, "saved on this device"):**
  - business quality 80%, the rest valuation;
  - inside quality: profitability & returns 28%, growth 22%, earnings quality & cash flow 28%, balance sheet 22%.
  - The "Default" note says the pillars are 25/20/25/20, with a "Reset to default" button. The displayed 28/22/28/22 is the same ratio, renormalized.
- **Fundamental score 85** = 80% × business quality **93** + 20% × valuation **51** (derived, checked: 0.8 × 93 + 0.2 × 51 = 84.6).
- **Verdict:** "High-quality compounder · Operating-company model · 12 years of data · high confidence". Strengths are listed (the top band) and weak spots (the bottom band: none).
- **Pillar metrics:** each is scored 0–100 by linear interpolation between two thresholds, which the tooltip states.

| Pillar (weight) | Score | Metric | Value | 0 at → 100 at | Metric score |
|---|---|---|---|---|---|
| Profitability & returns (25%) | 100 | ROCE, 5-year average | 61.0% | 8% → 25% | 100 |
| | | ROCE, latest year | 63.0% | 8% → 25% | 100 |
| | | ROE on normalized profit | 43.4% | 8% → 22% | 100 |
| | | Operating margin, 5-year average | 26.8% | 5% → 25% | 100 |
| | | Operating margin volatility (std dev) | 0.6 pp | 10 pp → 2 pp | 100 |
| Growth (20%) | 63 | Revenue CAGR, 5 years | 10.2% | 0 → 18% | 57 |
| | | Normalized profit CAGR, 5 years | 8.7% | 0 → 20% | 44 |
| | | Revenue CAGR, 10 years | 9.4% | 0 → 15% | 63 |
| | | Years with revenue growth | 100% | 50% → 90% | 100 |
| | | Revenue growth, trailing 12m YoY | 9.9% | −5% → 20% | 60 |
| Earnings quality & cash flow (25%) | 78 | CFO / EBITDA (5-year) | 0.72x | 0.40 → 0.90 | 64 |
| | | Years of positive FCF (of the last 5) | 5/5 | 1 → 5 | 100 |
| | | FCF / normalized profit (5-year) | 0.94x | 0.20 → 0.90 | 100 |
| | | Sloan accruals (profit − CFO) ÷ assets | −1.6% | 10% → −2% | 96 |
| | | Piotroski F-score, share passed | 50% | 33% → 89% | 30 |
| Balance sheet (20%) | 98 | Debt / equity | 0.10x | 1.50 → 0.10 | 100 |
| | | Net debt / EBITDA | −0.52x | 3.50 → 0.00 | 100 |
| | | Interest coverage (EBIT / interest) | 52.43x | 1.5 → 10 | 100 |
| | | Promoter holding change, about 1 year | 0.0 pp | −5 pp → +1 pp | 83 |

Pillar scores are the mean of their metric scores (derived, checked: growth (57 + 44 + 63 + 100 + 60) ÷ 5 = 64.8, shown as 63; so the metrics are probably weighted unequally, **unverifiable**).

### 3d. Earnings bridge, from reported to normalized (TTM)
- **Bridge lines:** revenue ₹2,83,248 cr; EBITDA ₹74,916 cr; other income ₹721 cr (recurring ₹721, one-off ₹0); reported PAT ₹51,858 cr; less one-offs ₹0; normalized PAT ₹51,858 cr.
- **The rule (stated):** "Normalized profit strips one-off other income (above 1.5x the company's own 5-yr median) after tax."

### 3e. Piotroski F-score, FY26 vs FY25: 4/8
- **Tests:** ROA > 0 ✓; CFO > 0 ✓; ΔROA ✗; CFO > normalized profit ✓; leverage fell ✗; current ratio "not testable from this data" (–); no new equity ✗; margin improved ✓; asset turnover improved ✗.
- **The score's denominator is 8,** because one test can't be run.

### 3f. Valuation models
| Model | Value | Method (stated) |
|---|---|---|
| Fair value (blend) | ₹1,999 (range ₹1,339–₹2,659) → "Overvalued · −21% to fair value" vs ₹2,546 | blend of the methods below; the weights are **unverifiable** |
| Two-stage DCF | ₹2,659 | base cash flow ₹43,557 cr = normalized NOPAT × (1 − reinvestment 19%), where reinvestment = growth ÷ ROIC; growth 8.7% for 5 years (the lower of revenue and profit history, capped at 20%), fading to 5% terminal by year 10; discount 12%; net debt −₹39,216 cr |
| Earnings-power value | ₹1,339 | normalized after-tax operating profit ₹53,644 cr at the 5-year average EBIT margin 24.7%, capitalized at 12%, less net debt |
| Reverse DCF | needs 8.1%/yr for 5 years vs 8.7% delivered | solve for the growth that makes the DCF equal today's price |
| Normalized P/E, EV/EBITDA | 17.8; 11.8 | with EBIT yield 7.9% and FCF yield 4.9% |
| Valuation score | 51 | mean of absolute (62: upside to fair value, implied vs actual growth, earnings and FCF yield, normalized P/E) and relative (41: P/E and P/B percentile vs peers) |

### 3g. Other blocks
- **Standardized statements:** 12 fiscal years, with Income statement / Balance sheet / Cash flow / Ratios tabs. Only the Income statement was captured; the other tabs are **unverifiable**.
- **Valuation vs industry peers:** "FAIR VS PEERS" (normalized P/E 17.8, P/B 7.74).
- **Trend:** "Cyclical" (operating margin over the last 8 quarters). This contradicts "Defensive" in [03:53].
- **Revenue doubles in 7.4 years; PAT doubles in 8.5 years** (derived: ln 2 ÷ ln(1 + 12-year CAGR)).
- **CANSLIM read:** 47/100, each letter scored 0–100 (C 20, A 20, N 50, S 60, L 40 with RS 61, I 40, M 100). It is labelled "not part of the fundamental score".
- **Operating margin trend:** quarterly, Dec 2024 to Sep 2026 (sparkline).
- **Snapshot peer-percentile (77/100, kept for comparison):** ROE 45.6% (100th percentile), operating margin 24.6% (92nd), revenue growth 11.2% (40th), earnings growth 15.0% (57th).
- **Industry leader** by business quality: ECLERX (100); TCS ranks 11 of 48.

### Charts
- Ratio-card sparklines; revenue/PAT bars; a quarterly OPM line; pillar score bars; and a valuation range with a price marker.

### Interactions
- Weight sliders with Reset (C, stored locally).
- Statement tabs.
- Yearly/Quarterly chart toggle.
- Links to Ratios and to "how industries are judged".

## 4. [04:02] Fundamentals ▸ Ratios
- **The same ratio framework as §3a,** with every ratio on a 10-year trend.
- **Year-on-year growth from filings:**
  - revenue growth (revenue − prev) ÷ prev = 4.58%;
  - profit growth = 1.35%.
  - Both formulas are written out in code-like form on the page.
- **Your ratios (C):** "Your own formulas from the company's yearly figures. They show on every stock's Ratios tab." It has a [New ratio] button, with the example `cfo / netProfit`.
  - The field list implied is revenue, profit, cash flow, debt "and more"; the full list is **unverifiable**.
- **Disclaimer:** "Educational analysis, not advice".

## 5. [04:05] Fundamentals ▸ Financials
- **Header tiles:** revenue ₹2,67,021 cr, net profit ₹49,454 cr, EPS ₹136.01, OPM 27% (Mar 2026).

**CAGR table:**

| Metric | 3y | 5y | 10y |
|---|---|---|---|
| Revenue | 5.8% | 10.2% | 9.4% |
| Net profit | 5.3% | 8.7% | 7.3% |
| EPS | 5.7% | 9.2% | 8.3% |

The rule (stated): consecutive 12-month periods only; a dash for incomplete, irregular or non-positive data.
- **Financial charts:** a Yearly/Quarterly toggle and 13 series (Sales, Sales growth, Expenses, Operating profit, OPM %, Other income, Interest, Depreciation, PBT, Tax %, Net profit, EPS, Dividend payout %). Only the labels were captured; the drawn data is **unverifiable**.
- **Annual P&L table:** 12 years (Mar 2015–Mar 2026), Screener's 13 rows. Horizontal scroll, with units stated.
- **Quarterly hub:**
  - **Header:** "Technology · Information Technology Services". Market cap 9,21,165 cr; float 1B; ROE +46%; ROCE +63%; D/E 0.10; P/E 17.85; P/S 3.25; P/B 7.74; EV/EBITDA 12.12; FII 9.01%; DII 13.57%; Promoter 71.77%.
  - **Its own caveat:** "13 quarters of income-statement history and 0 quarters of matching balance-sheet history … all ratios above are single-quarter figures (not annualized)".
  - **Quarterly trends:** Sales 73,188 cr (+11%), EBITDA 18,815 cr (+5%), EBITDA % 26%, PAT 13,934 cr (+15%), EPS 38.37 (+15%), P/E 53.44.
  - **All figures:** 13 quarters with YoY/QoQ for Sales, EBITDA, PAT and EPS; P/S, P/B and EV/EBITDA are all "—".
  - **Quality note:** the quarterly P/E of 53–120 is price ÷ single-quarter EPS, which is **misleading** by design. The page admits this.

## 6. [04:09] Fundamentals ▸ Trajectory

**Purpose.** Shows how the app's own reading of the stock changed each month, replayed with only the data known at the time.

**Controls:**
- range 1Y / 3Y / All;
- five series toggles (Quality, Valuation (intrinsic), Fundamental, Trend, Price), each showing its value and 1-year change;
- "Smooth the Trend line (3-month average; the faint line is each month)" (C, a checkbox).

**Values:**
- Quality 92.8 (−0.7 over 1 year), Valuation 58.4 (+14.9), Fundamental 85.9 (+2.4), Trend 84 (+34), Price ₹2,664.6.
- Latest phase: "B2 Accumulation Breakout".

**Market-cycle phase strip:**
- **73 monthly cells,** Dec 2020–Dec 2026, coloured bullish / bearish / neutral. Each tooltip names a phase code: B1 Strong Trending Markup, B2 Accumulation Breakout, B4 Weekly Oversold + Monthly Support, B6 MACD Zero-Line Crossover, B7 RSI Mid-Zone Breakout, B8 Overbought Continuation, B9 Short-Term Dip in Long-Term Uptrend, B11 Bullish Divergence, B12 BB Squeeze Resolution Upward, D1 Strong Downtrend, D5 Bearish Divergence, D6 Weekly Downtrend + Monthly Neutral, D7 MACD Weekly Zero-Line Bear Cross, D8 Upper BB Rejection, D9 Stochastic Bearish Cross Mid-Zone, D10 Lower BB Breakdown, N1 Sideways, N2 Mixed Signals, N4 Pre-Breakout BB Squeeze.
- **At least 19 codes appear.** The rule behind each is **unverifiable**.

**Period summaries:**
- 1Y: Quality −0.7 · Valuation +14.9 · Fundamental +2.4 · Trend +34 · price −13.8%.
- 3Y: −5.3 · +28.2 · +1.4 · +27 · −23.1%.

**Macro series** (four small charts, each with a full drawing toolbar, reset and settings):
- P/E (normalized) 18.7: from 27.5 to 18.7, high 36.5, low 14.9, 73 points.
- ROE (normalized) 43.4%: from 38.6% to 43.4%, high 53.9%, low 37.7%.
- ROCE (latest year) 63%: from 47% to 63%.
- P/B 8.1: from 10.6 to 8.1, high 16.92, low 6.82.

**Method (stated):**
- Annual results count 60 days after the year ends, and quarterly results 45 days after the quarter.
- Only the intrinsic valuation is used (the live score also blends peers).
- Split-adjusted closes. A past market cap uses **today's share count**, which is a known bias.
- Spikes mean new results or one-offs.

## 7. [04:15] Fundamentals ▸ Events

**Purpose.** Shows what is worth knowing now and what is coming: the calendar, filings and headlines, plus a measured view of how results usually move this kind of setup.

**Blocks:**
- **"What is worth knowing now":** "No results date, price adjustment or notable filing for TCS right now".
- **"Our screeners now":** Qullamaggie breakout · 5-star; Livermore pivot · near setup; Zanger momentum · pivot.
- **Corporate events:** 14 Oct dividend (₹12 interim); 8 Oct results. Each has a "filing ↗" link and its excerpt as a tooltip.
- **Latest exchange filings:** about 12 items, each with title, date, category and excerpt (NSE).
- **In the news:** 9 headlines (Google News) with source and age.

**Results-reaction model:**
- **The reaction (stated):** the move from the last close before the event to the first close after it, minus the Nifty 50's move over the same days.
- **The tilt** comes from 8 pre-event features: trend vs the 50- and 200-day averages, 3-month RS, the run-up, distance from the 52-week high, RSI, the last quarter's profit growth, and past reactions to its own results.
- **Out-of-sample test:**

| Tilt | Results | Beat Nifty | Average reaction |
|---|---|---|---|
| Positive | 1,654 | 42% | −0.43% |
| None | 4,958 | 41% | −0.47% |
| Negative | 1,654 | 38% | −0.69% |

- **Test set:** 8,266 results from Dec 2025 to Nov 2026, fitted on 20,896 earlier ones.
- **The page's own honesty note:** "Even a positive tilt stays below even odds… read it as better or worse odds than usual". The "typical move" is the median of the stock's own past reactions.

## 8. [04:20] Fundamentals ▸ Research (report)

**Header:**
- "Research report · Track 1: Manufacturing / Industrials / Metals / Cement / Chemicals". This is the **wrong track for an IT company**.
- "Quality check: INCORRECT · 37 figure checks · built 2026-12-07 19:04".
- 27 sections with a navigator (1/27); forecast columns marked E are a mechanical projection.

**Sections and what each adds** (beyond §1–§7):

| § | Section | Metrics and tables |
|---|---|---|
| 1 | Executive summary | Normalized P/E 17.8x, P/B 7.74x, ROE 49.0%, D/E 0.11x; strengths (+) and weaknesses (–); FY23–26 revenue, EBITDA margin, normalized PAT, EPS, ROE; chart of revenue and margin |
| 2 | Stock data & price performance | as §1, plus a rebased price vs Nifty chart |
| 3 | About | industry, HQ, employees, website; revenue breakup |
| 4 | Key highlights | the latest 5 quarters: Sales, PAT, OPM, EPS; YoY sentence; chart |
| 5 | Macro overview | IN10Y 7.29% (+32 bp in 3 months); CPI 6.09%; repo 6.00%; USD/INR 92.72; trade deficit $27B. A table of Nifty 50, India VIX, USD/INR, India 10Y, Brent, US 10Y, Gold, DXY, each with latest, 1-month change and trend |
| 6 | Company profile | product table |
| 7 | Leadership | key managerial personnel (tenure and pay "need the annual report") |
| 8 | Board | size 8 (2 executive); independent 5 (62%) vs the SEBI one-third; meetings 3 in two quarters; attendance 100%; committees (Audit 5, NRC 4, SRC 3, Risk 4); director table (position, tenure, listed boards: "—"). Source: NSE CG XBRL |
| 9 | Shareholding | 8 quarters, with the 1-year change sentence |
| 10 | Segment analysis | TTM revenue, PBIT and margin; share chart |
| 11 | Revenue analysis | 9-year CAGR 9.5%; an operating driver from filings (TCV, with its sentence) |
| 12 | Gross margin & EBITDA | EBITDA margin range over 10 years; gross margin "needs the raw-material line" |
| 13 | SG&A & cost structure | opex, depreciation, interest and other income, each as % of revenue (FY23–26) |
| 14 | Capex & depreciation | capex, depreciation, **capex ÷ depreciation** (0.61–0.75x), CWIP |
| 15 | Working capital | debtor, inventory and payable days; cash conversion cycle (81 → 93) |
| 16 | Cash flow | CFO, capex, FCF = CFO − capex, CFO/EBITDA, FCF/PAT; net debt |
| 17 | Moat | the 7 tests as a table; returns through the cycle (chart) |
| 18 | DuPont | net margin × asset turnover × equity multiplier = ROE (product) vs PAT ÷ average equity; ROA; on averaged balances |
| 19 | Comprehensive ratios | the ratio framework (the band and peer-median columns are empty here, "—") |
| 20 | DCF: WACC & assumptions | discount 12% (assumption); terminal 5%; stage-1 8.7%; risk-free 7.29%; beta 0.99 (weekly, about 2 years); ERP 7.2%; CAPM cost of equity 14.4%; WACC cross-check 14.4% (E 99% / D 1%) |
| 21 | DCF: FCFF & terminal value | ₹2,659 per share, marked **"INCORRECT"** by its own recompute check; 3×3 sensitivity (discount 11/12/13% × terminal 4/5/6%): ₹1,883–₹3,077. **Inconsistent:** the 12%/5% cell is ₹2,312, not ₹2,659 |
| 22 | Relative valuation | P/E percentile 67, P/B 15 (100 = cheapest); EV/EBITDA, earnings yield, FCF yield |
| 23 | ROIIC | rolling 3-year windows: Δ(after-tax operating profit) ÷ Δ(equity + debt); 52%–291% vs ROCE |
| 24 | Thesis & SWOT | built only from earlier pages; Opportunities and Threats "None identified from the data" |
| 25 | Current context | dated material filings |
| 26 | Risk analysis | "risks detected in this company's own numbers"; only the business-cycle row is shown |
| 27 | Financial summary | P&L, balance sheet and cash flow FY23–26, with FY27E/FY28E (revenue and PAT at the DCF stage-1 rate; EBITDA at the 3-year median margin; balance sheet not forecast); "equity raised beyond retained profit" |
| — | Not included (4) | industry overview, Porter's five forces, growth drivers, analyst coverage: each with the reason it was left out |

**Charts:** 13 small charts (revenue/margin, rebased price, quarterly sales/PAT, segment share, revenue and growth, EBITDA and margin, cost ratios, capex vs depreciation, working-capital days, cash flows, returns through the cycle, valuation range, ROIIC vs ROCE).

## 9. [04:24] Fundamentals ▸ Multibagger

**Purpose.** A long-term compounding screen. It combines a weekly trend trigger with valuation against the stock's own history and a quality gate.

**State:** "◎ Cheap watch · Valuation-confirmed". The tooltip reads "Valuation Z ≤ −1 and quality pass. Watch only, no entry". It is based on the completed week ending 2026-12-04, close 2546, data confidence HIGH.

**Chart 1 (weekly):**
- weekly candles, with Wilder RMA(10) in amber and RMA(30) in blue;
- ↑/↓ marks at bullish and bearish 10/30 crosses;
- "BO" marks a 26-week breakout on volume;
- a dashed red ATR trailing stop from the latest cross;
- price tags for the close, RMA30 and RMA10.

**Chart 2: weekly P/E with bands:**
- the P/E line, with mean, ±1σ and ±2σ bands, each from the prior 156 weeks only;
- bands start once 104 weeks exist;
- a series toggle list (6/6) with hide-all.

**"Why this matched":**
- RMA10 2382.62 is below RMA30 2536.20.
- The last bullish cross was 178 weeks ago.
- P/E 18.72 vs a 156-week mean of 24.85 (σ 5.79), so Z = −1.059.
- The P/E rests on only 4 fiscal-year EPS values, which the page calls "a coarse read".

**Gates:**

| Gate | Result |
|---|---|
| Bull cross ≤ 4 weeks | ✗ |
| Quality not failed | ✓ |
| Stage 2 | ✗ |
| Weekly RSI > 50 | ✓ |
| Volume/breakout confirm | ✗ |
| Quality pass | ✓ |
| Cheap within 26 weeks | ✓ |

**Quality gate (today's snapshot, not point-in-time):** positive earnings 17.847 ✓; ROE > 15% (0.456) ✓, with "ROCE not in hub"; D/E < 1 (0.099) ✓; earnings growth > 10% YoY (0.15) ✓.

**P/E definition (stated):** adjusted weekly close ÷ the last fiscal-year diluted EPS that was legally public. Dividend-adjusted prices lower old P/Es slightly.

**Past bullish crosses:**
- A sortable table: Week, Close, +4w, +13w, +26w, +52w.
- Rows: 2023-07-07 +3.7/+9.1/+12.9/+22.9%; 2023-06-02 …; 2023-02-03 …
- Note: "descriptive, not a forecast… a few good rows say nothing about the next one".
- Formula version "1.0.0": RMA on completed weekly closes, SMA-seeded. Source: Yahoo daily OHLC (split- and dividend-adjusted).

## 10. [04:29] Watchlists
- **Groups (a select):** My portfolio · All accounts (38); All smallcases (0); All market indices (149); then each index's constituents (Nifty 50 · 50, Next 50, 100, 200, 500 · 501, Total Market · 752, Midcap 150/100/50, Smallcap 100/50/250, Microcap 250, BSE…).
- **Rows:** a button per instrument showing name, kind ("Market index"), last completed close, the date, and change in points and % (tooltip "Completed close: 2026-12-07"), plus "Index ↗". 149 of 149 shown.
- **Controls:** + New; filter symbols; sort and filter; "select a chart tile first" (a click loads the symbol into the selected pane).
- **Notes:** it shows completed closes, not live prices. Nifty Quality 30 shows "No completed quote available".

## 11. [04:35] Options & OI
- **States:** "Not signed in at your broker yet. [Sign in at Zerodha]". One sign-in covers every device until the broker ends it (Zerodha: 06:00); it also brings in holdings; "Read-only: nothing is ever ordered".
- **Views:** OI by strike · Options chain · Implied volatility · Futures OI history.
- **No data captured,** so all metrics are **unverifiable**.

## 12. [04:40] Plan trade

**Tabs:** Plan / Read / Facts. Read and Facts were not captured.

**Inputs (C):**
- capital (₹);
- risk per trade 0.5 / 1 / 2%;
- entry (₹), with buttons that are probably "from the chart";
- stop-loss (₹).

**Outputs:**
- **"Buy –":** the quantity;
- **"Worth –":** position value = quantity × entry;
- **"You risk –":** quantity × (entry − stop).
- The quantity is derived as floor(capital × risk% ÷ (entry − stop)).

**Strategy (one of six):** Harris pullback, Kell price cycle, Livermore pivot, Minervini VCP, Qullamaggie breakout, Zanger momentum.

**"Before you save" checks:**
- stop distance (10.3% below entry);
- capital and risk set;
- "Not even one share fits this risk and stop";
- the position is a sensible share of capital;
- "The chart does not argue against a long trade";
- no company event in the next three weeks.

**Other:** "Why this trade? (optional)", [Save the plan], and "A plan to follow, not advice…". "Continue on the trading desk" is a link elsewhere.

## 13. [04:46] Plan trade + Script editor
- **Script editor overlay:** New script; Saved script; Script name; Indicator example; Strategy example; Save; Save as; Save & apply to chart.
- **Limits:** 0/250,000 characters. "Pine-style preview supports EMA, SMA, RSI, ATR, integer inputs, plots and simple long-only crossover strategies. No request.security, arrays, tables or external orders."

## 14. Visual design (all saves)
- **Hierarchy:**
  - a panel title ("Fundamentals · TCS") with section pills in a wrapping row;
  - cards on `surface-2` with 12–16 px radius;
  - an eyebrow label (uppercase, letter-spaced, 10–11 px) above an 18–20 px title;
  - values in JetBrains Mono.
- **Colour:**
  - purple primary for selection and accents (pill borders, the top stroke on ratio cards, sparklines);
  - green and red only for direction or state;
  - amber for "provisional" and "watch";
  - gold sparingly.
- **Density:** high. Labels are 10.5–12 px, and tables are compact with hairline rules.
- **Honesty devices used throughout:**
  - "Reported · not rated";
  - "change, not a quality rating";
  - source and retrieval date on every block;
  - "What these sources can't tell you";
  - the "Not included (4)" list;
  - a quality-check badge.
- **Reading affordances:**
  - every year's value sits in a tooltip on each sparkline;
  - each ratio's formula sits under its name;
  - each "Key here" badge marks a key ratio;
  - P25–P75 is printed next to each median.

## 15. Data-quality problems in the reference (so they are not copied)
1. **Research report:**
   - the track is "Manufacturing…" for an IT services company;
   - its own badges read "Quality check: INCORRECT" and "DCF … INCORRECT";
   - the headline DCF (₹2,659) disagrees with the sensitivity grid at the same inputs (₹2,312) [04:20].
2. **Beta** is 0.07 on Snapshot [03:26] and 0.99 in the report [04:20].
3. **ROE** is shown as 49.0% [03:26], +46% [04:05], 45.6% [03:58] and 43.4% "normalized" [03:58] without a single labelled basis.
4. **Headcount** "56 people" [03:53] (an extraction error).
5. **"No export or foreign-currency revenue … domestic-facing"** for TCS [03:53] (wrong), and coal/gas commodity sensitivity for IT [03:53].
6. **The value chain** names EVERESTIND from a quote by Everest *Group* (the analyst firm) [03:53].
7. **"Defensive / steady"** [03:53] vs **"Trend: Cyclical"** [03:58].
8. **Quarterly P/E** of 53–120 from single-quarter EPS [04:05].
9. **Trajectory** market caps use today's share count [04:09].
10. **The multibagger P/E** rests on 4 fiscal-year EPS values; its quality gate is not point-in-time [04:24].
11. **Moat** "#1 of 43 by market cap" [03:53] vs "11 of 48 by business quality" [03:58]: different peer sets, not explained.

The design lesson: show every metric once, with one basis and a label for that basis.
