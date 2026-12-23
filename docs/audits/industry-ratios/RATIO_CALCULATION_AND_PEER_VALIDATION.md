# Ratio calculation and peer validation (P6)

Read-only audit, 23 Dec 2026. Checks ran on production `fa_metric_data_points` (2.68 M rows, 2,613 companies) inside
read-only transactions. The ledger's annual periods are ISO dates such as `2026-03-31`, plus `TTM`.

## 1. Calculation checks on real data (FY ending 31 Mar 2026, consolidated, 1,878 companies with Screener ROCE)

| Check | Result | Meaning |
|---|---|---|
| Screener annual ROCE (`bs_ratio_roce_percent`) against EBIT ÷ **closing** (equity capital + reserves + borrowings), with EBIT = operating profit + other income − depreciation | 518 of 1,878 (28%) within 0.5 points | Screener does not use closing capital |
| The same, against EBIT ÷ **average** of FY25 and FY26 capital employed | **1,003 of 1,878 (53%) within 0.5 points**; median absolute gap 0.45 points, 90th percentile 3.1 points | Screener's ROCE is close to EBIT (including other income) ÷ average (net worth + borrowings). The remaining gaps are probably items such as lease liabilities or other borrowings, which this audit did not resolve. |
| The page's "ROCE (average capital employed)" = operating income ÷ average (total assets − **current liabilities**) | **Not computable.** The ledger has `total_assets` and `other_liabilities` (current and non-current together) but no current-liabilities line | Data gap. It needs NSE XBRL current liabilities (NSE first), or failing that the Screener balance-sheet schedule. Until then, show only Reported ROCE, which keeps to your ROCE-from-Screener rule. |
| Screener OPM (`pnl_opm`) against operating profit ÷ sales | 1,758 of 1,878 (94%) within 0.5 points | OPM is operating profit ÷ sales: before depreciation and excluding other income. It is close to EBITDA but it is **not verified reported EBITDA**. |
| OPM against EBIT margin (operating profit − depreciation, ÷ sales) | median gap **3.0 points** | Mixing OPM, EBIT margin and EBITDA margin moves a company by about 3 points, more than many peer spreads. The page's rule ("never mix") is needed. |

## 2. Basis, period and fiscal-year checks

| Check | Result |
|---|---|
| Latest annual statement per company | 2,579 standalone and 2,031 consolidated end on 31 Mar 2026 |
| Companies with **no consolidated** statements | 394 (standalone only) |
| Companies whose **latest consolidated FY is older than the latest standalone FY** | **167**, some with consolidated data stopping in 2016–2022 |
| FY-end month of the latest annual statement (2,608 companies) | March 2,583; December 21; June 2; September 2 |
| Companies whose FY-end month changed at some point in their history | 48 |

**Consequences for the app's existing peer code:**
- **Mixed bases:** `backend/app/fundamental/framework/peer_stats.py:86` and `:182` pick consolidated where present,
  else standalone, **per company**. One peer set therefore mixes bases, and the output counts them (`:196`). The
  page's rule is never to mix: compare like basis only, or show two sets.
- **Stale consolidated data:** consolidated-first also picks a stale consolidated year over a current standalone
  year for the 167 companies above. The two-year staleness window (`peer_stats.py:64`, 730 days) allows an FY25
  figure into an FY26 peer set. Older figures are dropped, and the company is not switched to its other basis.
- **TTM and FY mixed:** TTM and FY figures sit in one comparison (`peer_stats.py:51` OPM is TTM, ROCE is annual;
  `:100`). The page's rule is annual measures on complete fiscal years, so a new quarter does not change the period.
- **FY-end not matched:** FY-end is not matched anywhere. The 25 companies with a non-March year end are compared
  with March companies.

## 3. Ratio specification (per ratio, as a proposed registry entry would hold it)

Class: A source-backed, B reference framework, C app-specific, D proposed (see SOURCE_VERIFICATION_REGISTER.md).

| Ratio | Formula (proposed canonical) | Inputs and source | Period | Edge cases | Class |
|---|---|---|---|---|---|
| Reported ROCE | provider value as published | `bs_ratio_roce_percent` (annual), `sr_roce_percent` (current), Screener | FY | label "Screener ROCE", never relabelled | C (your rule) |
| ROCE, average capital employed | operating income ÷ avg(TA − CL) × 100 | needs current liabilities (gap) | FY, opening and closing | negative or zero denominator: not rated | B |
| Reported OPM | provider OPM % | `pnl_opm` | FY (not TTM in peer sets) | negative: shown, ranked as a value | C |
| EBIT margin | (operating profit − depreciation) ÷ sales | `pnl_*` | FY | label clearly "excludes other income" | B |
| EBITDA margin | **reported** EBITDA ÷ total revenue | needs a verified EBITDA (results or XBRL); Screener operating profit is not used as a substitute | FY | missing: not shown, never substituted with EBIT or OPM | B |
| OCF ÷ reported operating profit | CFO ÷ operating profit, same FY | `cf_operating_cash_flow`, `pnl_operating_profit` | FY | operating profit ≤ 0: not rated | B |
| OCF ÷ EBITDA | CFO ÷ reported EBITDA | needs EBITDA | FY | EBITDA ≤ 0: not rated | B |
| Revenue growth, YoY | sales FY ÷ sales FY−1 − 1 | `pnl_sales` | two complete FYs | FY−1 ≤ 0: not rated; merger or demerger years flagged | B |
| Revenue growth, 5-yr CAGR | (sales FY ÷ sales FY−5)^(1/5) − 1 | `pnl_sales` | six FYs | any year missing: not rated | B |
| Asset turnover, average assets | sales ÷ avg(TA FY, TA FY−1) | `pnl_sales`, `total_assets` | FY | first year: not rated | B |
| ROE, average equity | PAT ÷ avg(equity capital + reserves) | `pnl_net_profit`, `equity_capital`, `reserves` | FY | negative equity: not rated | B (bank method stays as in `bank_roe_engine.py`) |
| Working capital days, receivable days, CCC | provider values | `bs_ratio_*` | FY | **context only, never ranked** (page rule) | B |
| Net debt ÷ EBITDA | (borrowings − cash and liquid investments) ÷ EBITDA | cash key not verified in this audit | FY | EBITDA ≤ 0: not rated | B |
| P/E, P/B, EV/EBITDA | price-based | `sr_*` | current | loss-makers: P/E not shown | B; valuation context only |
| Lender ratios (GNPA, NNPA, NIM, CASA, CRAR, ROA) | as disclosed under RBI definitions | `gross_npa` [13 companies], `net_npa` [13], `nim` [52], `casa_ratio` [10], `capital_adequacy_ratio` [10] | FY or quarter as disclosed | coverage is too low for peer statistics today | A or B per P4 |
| Insurer ratios (solvency, VNB margin, persistency, combined ratio) | as disclosed under IRDAI forms | **no ledger keys** | FY | needs new ingestion | A or B per P4 |
| Operating KPIs (order book, capacity utilisation, occupancy, ARPOB, RevPAR, bookings) | reported only | `qtr_*` keys: order backlog 30 companies, bed occupancy 8, capacity utilisation ≤ 2 | as reported | never estimated | B |

## 4. Peer rules (page) against the app

| Rule | Page | App today | Gap |
|---|---|---|---|
| Group | business model (curated > provisional > review) | `peer_stats.py`: basic industry, then industry, with ≥ 8 (`:43`, `:160-165`); `pipeline/peer_selection.py`: basic industry → industry → **sector** (`:117-126`), at least 2, at most 6 | No model layer. `peer_selection.py` reaches the broad sector, against your like-for-like rule. |
| Median | n ≥ 4 | quartiles and percentile only at n ≥ 8 | thresholds differ |
| Quartiles | n ≥ 10 | n ≥ 8 | lower than the page's |
| P10 / P90 | n ≥ 20 | not computed | — |
| Provisional model | descriptive only, no rank | ranks (percentile) whenever n ≥ 8 | rank shown on provisional groups |
| Basis | never mixed | mixed per company | see §2 |
| Period | complete FY, same FY | up to 730 days old, TTM mixed in | see §2 |
| Provider | same provider | Screener throughout (good); lender and insurer ratios would come from filings | must be labelled when sources differ |
| Score | none for business-model peers | `peer_stats` is display only (good); sector frameworks score fixed thresholds | see the gap analysis |

## 5. Peer counts if the page's rules were applied

From BUSINESS_MODEL_CLASSIFICATION_AUDIT.md §3 (consolidated, FY ending 31 Mar 2026). These count companies; the rule
applies per ratio, so a ratio with gaps can fall into a lower tier:
- **20+ (P10/P90 allowed):** automotive components 86, civil construction 83, real estate developers 79, specialty
  chemicals 58, IT-enabled services 59, IT consulting 50, steel downstream 45, logistics 32, hotels 30, packaging 28,
  commodity chemicals 29, cement 26, crop protection 20, vehicle manufacturers 20, plastic products 23, jewellery 23,
  textiles 67, plus the review groups pharma (103), aerospace and defence (23), heavy electrical (25), industrial
  products (60) and other electrical (33). The review groups need a split first.
  Band frameworks: NBFCs and housing finance 68, power 37, metals 31, banks 23.
- **10–19 (quartiles):** cables 10, pumps and compressors 11, fertilizers 13, garments 19, hospitals 19, household
  appliances 16, software products 17, packaged food 12, specialty retail 12, steel production 12, sugar 14,
  breweries 15. Band frameworks: retail 19, exchanges and AMCs 15, telecom 12, diagnostics 10.
- **4–9 (median only):** castings 7, paints 8, personal care 8, paper 6 (21 standalone), life insurance 4, defence
  shipbuilding 4. Review groups: computer hardware 9, consumer electronics 9, healthcare research 6.
- **Under 4 (no statistic):** general, health and reinsurance (6 together, 2 consolidated), airlines (2
  consolidated), most semiconductor models.

**Recommendation (D):** compute peer statistics **separately per basis**. Use the
subject company's own basis. If that set is below the peer minimum, either compare the subject **and** its peers on the
other basis, labelled, or show no statistic. Never pool the two, and never set a consolidated figure against standalone
peers.

## 6. Validation plan for any build (no run now)

- **Gold set:** extend `backend/tests/gold/financials` with about 10 companies × the first-level ratios. Hand-check
  them against the Screener page and NSE XBRL, keeping to the existing gold-set rule. Include one company each with
  a non-March FY, consolidated data older than standalone, negative EBITDA and negative equity.
- **Property tests:**
  - no peer set mixes bases or FYs;
  - n < 4 gives no median;
  - n < 10 gives no quartile;
  - n < 20 gives no P10/P90;
  - a provisional model gives no rank;
  - context-only ratios are never ranked.
- **Reconciliation:** Reported ROCE stays identical to Screener's value (your ROCE rule). The 53% match in §1 is a
  description of Screener's method, not a replacement.

The queries behind every database figure are in [appendix/QUERIES.md](appendix/QUERIES.md).
