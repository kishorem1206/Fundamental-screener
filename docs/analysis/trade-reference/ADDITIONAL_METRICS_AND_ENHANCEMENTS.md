# Additional metrics and enhancements

Every item carries one label:
- **[REF]:** in Sundar Anna's reference, proposed for adoption.
- **[OURS]:** already in our app. The proposal only exposes or presents it.
- **[NEW]:** my own proposal, not in the reference.

House rules hold throughout:
- NSE first; ROCE from Screener only.
- Credit ratings never feed a score.
- Nothing is a recommendation.
- Existing methods are not changed. New figures sit beside them, labelled.
- No 1-minute data.

Data sources named below are tables in `backend/app/infrastructure/database/models.py`.

## A. Valuation

### A1. Reverse DCF: the growth the price implies [REF]
- **Formula:** solve for g in `Σ_{t=1..5} FCF₀(1+g)^t/(1+r)^t + TV(g_fade…)/(1+r)^N − net debt = market cap`. Use bisection on g, with every other input from our existing DCF (`bie/valuation.py` / `framework/valuation.py` `_deep_report`).
- **Data:** the existing DCF inputs and the current price.
- **Reading:** implied g against the 5- and 10-year delivered revenue and profit CAGR. "The price needs 8.1% a year; the company delivered 8.7%" is clearer than any fair value.
- **Limits:** it inherits the DCF's discount rate and terminal assumptions. Show it only where the DCF itself is valid; not for lenders, which have their own ROE method.

### A2. Normalized-profit bridge [REF]
- **Formula:**
  - one-off other income = max(0, other income − 1.5 × median(other income, 5 years));
  - normalized PAT = reported PAT − one-off × (1 − effective tax rate).
- **Data:** the Screener P&L (other income, tax %), TTM and annual.
- **Reading:** this shows how much of the profit is repeatable. It feeds a *labelled* normalized P/E next to our reported P/E.
- **Limits:** it misses one-offs booked in operating lines, which P&L Intelligence's income-quality checks cover. It **doesn't replace** `core_ttm`; it is shown alongside.

### A3. Own-history P/E and P/B bands with a Z-score [REF, extends OURS]
- **Formula:**
  - weekly P/E = adjusted close ÷ the EPS legally public at that date (filing date + 0);
  - mean and σ over the prior 156 weeks only, with Z = (P/E − mean) ÷ σ;
  - the same for P/B.
- **Data:** `price_bars_daily` (NSE 2006+); EPS and book value by period from Screener, with filing dates from NSE results.
- **Reading:** "cheap vs its own history" has a scale. Today `historical_valuation.py` gives a percentile and a ±15% band.
- **Limits:**
  - Book value per share uses today's face value in the stored band; this is a known flaw (memory note). Compute it as net worth ÷ (net profit ÷ EPS).
  - A regime change (re-rating) makes old bands misleading.
  - Show n (weeks, EPS points) next to every band.

### A4. Valuation-range strip [REF, presents OURS]
- **What:** one horizontal strip with each method's value (DCF, EPV, historical multiple, peer multiple) as a ±10% bar and the price as a line.
- **Data:** the existing fair values (`research_more.fair_values`).
- **Reading:** the spread between methods is itself information, and wide disagreement means low confidence.
- **Limits:** none new; it is a presentation of existing values.

## B. Returns and capital allocation

### B1. ROIIC on rolling 3-year windows [REF]
- **Formula:** ROIIC = Δ NOPAT ÷ Δ(equity + debt) over t−3 → t, where NOPAT = EBIT × (1 − tax rate).
- **Data:** the Screener P&L and balance sheet (12 years).
- **Reading:** whether new capital earns more or less than the old (ROCE). ROIIC falling below ROCE warns of diminishing returns.
- **Limits:**
  - noisy when Δ capital is small or negative; show "n/m" if |Δ capital| < 5% of capital;
  - buybacks distort the denominator;
  - lenders are excluded.

### B2. Capex ÷ depreciation and CWIP ÷ fixed assets [REF]
- **Formula:** capex (cash flow) ÷ depreciation (P&L); CWIP ÷ net block.
- **Reading:** above 1 means the asset base is growing; high CWIP means capacity is coming.
- **Limits:** acquisitions are not in capex, and asset-light businesses read low by nature. Compare within the sector only.

### B3. Moat evidence card [REF]
- **Tests** (all from our own data):
  1. ROCE ≥ 15% in n of 10 years, counting double. This uses Screener ROCE (house rule).
  2. Worst-year ROCE.
  3. OPM standard deviation over 10 years.
  4. The 5-year OPM premium over the industry median.
  5. Revenue CAGR with a ROCE average.
  6. FCF ÷ PAT over 5 years.
  7. Size rank in the basic industry.
- **Data:** Screener history, `fa_bulk_metrics`, industry peers (basic industry first, as the peers rule requires).
- **Reading:** evidence of durable returns, shown as Pass/Fail with the numbers.
- **Limits:**
  - it is evidence, not a moat rating;
  - cyclical peaks can pass test 1;
  - **it never feeds a score.**

## C. Peer context

### C1. Industry median with P25–P75 and n comparable [REF]
- **Formula:** for each ratio, take the quartiles over peers with a matched fiscal-year end, the same source and the same consolidation basis. Peers fail the match if they lack the metric; print the n.
- **Data:** the `fa_bulk_metrics` universe; basic industry, falling back to industry.
- **Reading:** "27% vs median 18% (P75 20%)" separates top quartile from merely above median.
- **Limits:**
  - small industries (n < 8) should show "too few peers" rather than quartiles;
  - outliers stay in the list but are winsorized at P5/P95 for the medians.

### C2. Leader in the industry by quality, and rank n of N [REF, presents OURS]
- **Data:** `framework/sector_rank.py`.
- **Limits:** state which peer set: basic industry, not the broad sector.

## D. Events and price behaviour

### D1. Results reaction: the stock's typical move [REF]
- **Formula:** for each past result date d in `results_calendar` (or NSE results filings), reaction = (close_{first after} ÷ close_{last before} − 1) − (Nifty's same-window return). Typical move = median |reaction| over the last 12 results, plus the up/down count.
- **Data:** `results_calendar`, NSE filings, prices from 2006, `market_index_daily`.
- **Reading:** how much the stock usually moves on results, which sets expectations and position size.
- **Limits:**
  - a small n per stock (8–12 events);
  - the timing of after-hours results must be handled (the first close after the release time).

### D2. Results-reaction tilt, universe-wide [REF]
- **What:** a model over pre-event features (trend vs 50/200 DMA, 3-month RS, run-up, distance from the 52-week high, RSI, last profit growth, own past reactions). It reports only how the odds compare with the base rate, with an out-of-sample table.
- **Limits:**
  - the reference's own test shows a weak edge (42% vs 38% beat Nifty);
  - it must be shown as odds against the base rate, **never a call**;
  - build only after D1, and publish its test table next to it.

### D3. "Worth knowing now" box [REF]
- **What:** the next results date (`results_calendar`), pending corporate actions (`nse_corporate_actions`), material filings in the last 7 days (`governance_events`), and an SEBI-order match (`sebi_order_matches`).
- **Limits:** none; presentation only.

## E. Momentum factors (context, not scored)

### E1. Cross-sectional 12-1 momentum percentile [REF]
- **Formula:** the return from t−12 months to t−1 month, ranked across the active universe (about 2,624 stocks).
- **Data:** `price_bars_daily`.
- **Limits:** it is a factor, not a setup; show it as a percentile only.

### E2. Residual momentum [REF]
- **Formula:**
  - regress the stock's monthly returns on Nifty and its sector index over 36 months;
  - take the residual's cumulative 12-1 return ÷ its σ;
  - rank across the universe.
- **Data:** `market_index_daily`, sector index mapping.
- **Limits:** needs 36 months of history, and sector index mapping errors bias it.

### E3. Volatility-adjusted momentum [REF]
- **Formula:** 12-1 return ÷ annualized daily σ.
- **Limits:** penalizes volatile growth stocks by design.

All three go in a "Factor context" strip and **never into the framework scores**.

## F. History of our own readings

### F1. Monthly score trajectory, point-in-time [REF]
- **Formula:** for each month-end m, rebuild quality, valuation and trend using only filings public by m. Use the **actual NSE filing dates** we hold, rather than the reference's +60/+45-day approximation.
- **Data:** Screener annual and quarterly history, filing dates, prices (2006+).
- **Reading:** whether the business is improving or the price is merely moving. It also tests our own scores.
- **Limits:**
  - heavy, so it must be computed incrementally and cached per stock;
  - past market caps must use the share count at the time (the reference uses today's).

### F2. Stage history strip instead of B/D/N phase codes [NEW]
- **What:** a monthly strip of Weinstein stage (1–4) from `stage_history`, which we already compute and have documented.
- **Reading:** it does the same job as the reference's phase strip, without 19 undocumented codes.
- **Limits:** stage history only exists from when the screen began, unless it is backfilled (prices from 2006 allow it).

## G. User-defined analysis

### G1. Your ratios: user formulas over yearly fundamentals [REF]
- **What:** reuse our server-checked expression language (`backend/app/technical/chart/script.py`) with fundamental fields: revenue, ebitda, pat, cfo, capex, debt, equity, assets, shares, dividends and the rest. Examples: `cfo / pat`, `capex / dep`.
- **Data:** the Screener annual series.
- **Limits:**
  - per user, display only, never in scores;
  - the field list must state units and source.

## H. My own proposals [NEW]

### H1. Earnings-quality gap
- **Formula:** cumulative 5-year (PAT − CFO) ÷ cumulative PAT.
- **Reading:** a persistent positive gap means profits are not turning into cash.
- **Data:** Screener.
- **Limits:** working-capital-heavy growth phases read high; compare within the sector. It complements our Sloan accruals: a single-year measure next to a 5-year one.

### H2. Margin position in its own range
- **Formula:** percentile of TTM OPM within its 12-year annual history, with the two-quarter trend direction.
- **Reading:** the reference shows a single-stock cycle read [03:53]. This brings it into Overview for every stock, so it is easy to tell whether margins are near a peak.
- **Limits:** structural change (mix shift) breaks comparability.

### H3. Ownership-change signal
- **Formula:** 4-quarter change in FII and DII %, ranked within the basic industry.
- **Data:** `shareholding`.
- **Reading:** institutional accumulation or distribution against peers, not in absolute terms.
- **Limits:** index inclusions cause mechanical changes.

### H4. One-basis ROE label everywhere
- **What:** not a new metric, but a guard. Every ROE shown names its basis: reported, average-equity or normalized. This avoids the reference's four different ROEs.

## I. Deliberately not proposed
| Item | Why not |
|---|---|
| Market-cycle phase codes (B1…D10) | Undocumented rules; F2 does the job with documented stages |
| Mechanical FY+1/+2 projections | We hold labelled consensus estimates (`forward_estimates`); a mechanical projection would add a second, weaker forecast |
| Quarterly P/E on single-quarter EPS | Misleading |
| Generic commodity or export text | House rule: no generic industry text |
| Sharia "compliant" flag | Only with a cited, published rule set (debt, interest income and non-permissible revenue thresholds). Otherwise skip it |
| Smallcases | No source |
| Community chat, PWA install | Outside a personal research app |

## J. Coverage: what each reference save contributes here
| Save | Panel | Items in this document |
|---|---|---|
| 03:26 | Snapshot | E1–E3 factor momentum; D3 "now" box (with 04:15); A4 range strip |
| 03:53 | Business | B3 moat; H2 margin position (its cycle read); segment shares (gap §3) |
| 03:58 | Fundamentals | A1 reverse DCF; A2 normalized bridge; C1 quartiles; C2 leader rank |
| 04:02 | Ratios | G1 Your ratios; C1 |
| 04:05 | Financials | nothing new: everything is already ours (gap §6); quarterly P/E rejected (§I) |
| 04:09 | Trajectory | F1 monthly replay; F2 stage strip instead of phase codes |
| 04:15 | Events | D1 typical move; D2 tilt; D3 "now" box |
| 04:20 | Research | B1 ROIIC; B2 capex/depreciation; A1 and A4; mechanical forecast rejected (§I) |
| 04:24 | Multibagger | A3 own-history P/E and P/B bands with Z |
| 04:29 | Watchlists | nothing new: presentation only (roadmap R8) |
| 04:35 | Options & OI | nothing new: ours already reads NSE without a login (gap §12) |
| 04:40 | Plan trade | nothing new in metrics: presentation of D7 sizing (roadmap R9) |
| 04:46 | Plan trade + Script editor | G1 reuses our script checker; ours is already richer (gap §13) |
