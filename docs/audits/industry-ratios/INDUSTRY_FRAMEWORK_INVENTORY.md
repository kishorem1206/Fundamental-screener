# Industry framework inventory (P1)

Read-only audit, 23 Dec 2026. Source: Mindful Finance "Ratios by industry" page, saved 23 Dec 2026 00:53, engine `business-model-context-v3`. Parsed from the page's visible text into [appendix/framework_catalogue.json](appendix/framework_catalogue.json) and [appendix/ratio_dictionary.json](appendix/ratio_dictionary.json). Curated example companies are reference data, not recommendations.

## 1. Counts

| Type | Count | How ratios are compared |
|---|---|---|
| Business-model peer comparison | 55 | Higher / Lower relative to peers, or Context only. No score, no good/fair band |
| Industry reference bands | 25 | Fixed good / fair thresholds on first-level ratios; most supporting ratios unrated |
| Classification under review | 2 | No ratios; no generic peer rating until the model is identified |
| **Total** | **82** | Matches the page header (82 = 55 + 25 + 2) |

- Ratio rows across all frameworks: **698** (420 first-level, 278 supporting). The supporting count matches the rows parsed for all 77 frameworks that state one.
- Distinct ratio labels: **66**. Business-model frameworks with Indian examples: 17; US examples only: 5; none: 33.
- Semiconductor frameworks (7) are written mostly around US companies; only MOSCHIP and RIR are Indian examples.
- The page cites **no sources** for any definition or threshold: every item is class B (reference framework) until P4 finds an official source.

## 2. The page's rules (verbatim summary)

1. **Identify the business model.** Curated company mappings take priority; specific business descriptions and industry classifications can give provisional models; unclear cases are held for review.
2. **Compare like with like.** Peers must match fiscal-year end, data provider and accounting basis. A provisional mapping shows descriptive peer statistics only, not a ranking. Standalone and consolidated are never mixed.
3. **Evidence, not fixed scores.** ≥4 comparable peers for a median, ≥10 for quartiles, ≥20 for 10th/90th percentiles. No absolute score or good/fair band for business-model peers.
4. **Periods and definitions.** Working capital, receivable days and cash conversion are context, not quality grades. Annual measures use complete fiscal years. Reported ROCE and OPM stay separate from calculated ROCE, EBIT and verified EBITDA. Missing values are not rated or invented.
5. Industries outside the business-model framework use the reference bands. Valuation is separate context, not a quality score.

## 3. Ratio dictionary

Uses = rows across the 82 frameworks. Data mapping is this audit's (class C), checked against the production ledger `fa_metric_data_points` on 23 Dec 2026 (company counts in brackets; 2,613 companies in the ledger).

| # | Ratio (page label) | Uses | First-level | Comparison | Definitions on page | Data needed | App source today | Availability |
|---|---|---|---|---|---|---|---|---|
| R01 | Reported ROCE | 46 | 39 | Higher relative to peers 46 | 1 | provider ROCE | `sr_roce_percent` [2,136, consolidated only]; `bs_ratio_roce_percent` [2,458, both bases] | Available |
| R02 | Reported OPM | 46 | 45 | Higher relative to peers 46 | 1 | provider OPM % | `pnl_opm` [2,607] | Available |
| R03 | Operating cash flow / reported operating profit | 46 | 46 | Higher relative to peers 46 | 1 | CFO, operating profit, same FY | `cf_operating_cash_flow` [2,608] ÷ `pnl_operating_profit` [2,609]; Screener's own `cf_cfo_ebitda_…` [2,185] | Computable |
| R04 | Revenue growth, annual YoY | 45 | 40 | Higher relative to peers 45 | 1 | revenue FY and FY−1 | `pnl_sales` [2,609] | Computable |
| R05 | Asset turnover (average assets) | 39 | 13 | Higher relative to peers 39 | 1 | revenue, total assets FY and FY−1 | `pnl_sales`, `total_assets` [2,609] | Computable |
| R06 | Cash conversion cycle | 37 | 9 | Context only 36, band-unrated 1 | 12 | receivable, inventory, payable days | `bs_ratio_cash_conversion_cycle` [2,464] | Available (provider) |
| R07 | Reported working capital days | 34 | 5 | Context only 34 | 11 | provider WC days | `bs_ratio_working_capital_days` [2,464] | Available |
| R08 | ROCE (average capital employed) | 33 | 33 | Higher relative to peers 33 | 1 | operating income; total assets and current liabilities, FY and FY−1 | `total_assets` yes; **current liabilities not in the ledger** (Screener gives `other_liabilities`, current + non-current) | Gap: not computable as defined |
| R09 | Reported receivable days | 27 | 0 | Context only 27 | 8 | provider debtor days | `bs_ratio_debtor_days` [2,464] | Available |
| R10 | Capacity utilisation | 26 | 8 | Higher relative to peers 20, band-unrated 3, band 3 | 2 | reported utilisation % | `capacity_utilization` [1], `qtr_svc_capacity_utilization` [2], `qtr_it_utilization` [1], `utilization_rate` [1] | Gap: ~0 coverage |
| R11 | FCF ÷ profit, 5-yr | 21 | 4 | band-unrated 17, band 4 | 1 | FCF and PAT, 5 FY | `cf_free_cash_flow` [2,608], `pnl_net_profit` [2,609] | Computable |
| R12 | Revenue growth, 5-yr CAGR | 21 | 6 | band-unrated 15, band 6 | 1 | revenue FY and FY−5 | `pnl_sales` | Computable |
| R13 | Net debt / EBITDA | 18 | 12 | band 12, band-unrated 6 | 1 | borrowings, cash, EBITDA | `borrowings` [2,466]; cash not checked as a ledger key in this audit; `bs_net_debt_to_ebitda` [51] | Partial |
| R14 | P/E (normalised) | 17 | 8 | band-unrated 9, band 8 | 1 | price, earnings ex one-offs | `sr_pe_ratio` [1,945] is **not normalised**; exceptional items not separated | Partial: definition differs |
| R15 | EV / EBITDA | 17 | 11 | band 11, band-unrated 6 | 1 | market cap, net debt, EBITDA | `sr_market_cap` [2,227], `borrowings`, `pnl_operating_profit` | Computable (cash caveat) |
| R16 | Operating margin | 17 | 16 | band 16, band-unrated 1 | 1 | EBITDA ÷ revenue | `pnl_opm` (Screener OPM = operating profit ÷ sales, excludes other income) | Available (label clash, see §4) |
| R17 | EBIT margin | 16 | 8 | Higher relative to peers 16 | 1 | operating profit − depreciation, ÷ revenue | `pnl_operating_profit`, `pnl_depreciation`, `pnl_sales` | Computable |
| R18 | EBITDA margin | 14 | 13 | Higher relative to peers 14 | 1 | reported EBITDA ÷ total revenue | no verified reported EBITDA; Screener operating profit is not 'reported EBITDA' | Gap: needs verified EBITDA (filings/XBRL) |
| R19 | ROCE | 14 | 13 | band-unrated 1, band 13 | 1 | operating profit ÷ (debt + equity) | `sr_roce_percent` | Available (provider basis) |
| R20 | Operating cash flow / EBITDA | 13 | 13 | Higher relative to peers 13 | 1 | CFO ÷ reported EBITDA | as EBITDA margin: reported EBITDA not verified | Partial |
| R21 | Order book / revenue | 10 | 7 | Higher relative to peers 10 | 1 | order book (filings), revenue | `qtr_capgoods_order_backlog` [30], `qtr_util_order_backlog` [5], `qtr_tel_order_backlog` [3] | Gap: low coverage |
| R22 | R&D / revenue | 9 | 2 | Context only 9 | 1 | R&D expense (annual report) | no ledger key found | Gap |
| R23 | Profit growth, 5-yr CAGR | 9 | 1 | band-unrated 8, band 1 | 1 | PAT FY and FY−5 | `pnl_net_profit` | Computable |
| R24 | P/B | 8 | 6 | band 6, band-unrated 2 | 1 | price, book value | `sr_book_value` [2,185], `sr_current_price` [2,227] | Available |
| R25 | Dividend yield | 7 | 1 | band-unrated 6, band 1 | 1 | dividend, price | `sr_dividend_yield` [2,227] | Available |
| R26 | ROCE, 5-yr average | 6 | 5 | band 5, band-unrated 1 | 1 | ROCE history | `bs_ratio_roce_percent` (annual) | Computable |
| R27 | Asset turnover | 6 | 1 | band-unrated 5, band 1 | 1 | revenue ÷ assets | `pnl_sales`, `total_assets` | Computable |
| R28 | Occupancy | 5 | 5 | Higher relative to peers 2, band 3 | 2 | reported occupancy % | `qtr_healthcare_bed_occupancy` [8]; hotel occupancy not found | Gap: low coverage |
| R29 | ROE | 5 | 5 | band 5 | 1 | PAT ÷ equity | `sr_roe_percent` [2,130] | Available |
| R30 | Margin stability (std dev, pts) | 5 | 1 | band-unrated 4, band 1 | 1 | OPM history | `pnl_opm` annual | Computable |
| R31 | Working capital days | 5 | 2 | band-unrated 3, Context only 2 | 2 | provider WC days | `bs_ratio_working_capital_days` | Available |
| R32 | Debtor days | 5 | 1 | band-unrated 4, Context only 1 | 1 | provider debtor days | `bs_ratio_debtor_days` | Available |
| R33 | Solvency ratio | 4 | 4 | Higher relative to peers 4 | 1 | IRDAI solvency (public disclosure) | no ledger key found | Gap |
| R34 | ROE (average equity) | 4 | 4 | Higher relative to peers 4 | 1 | PAT ÷ avg (equity capital + reserves) | `pnl_net_profit`, `equity_capital`, `reserves` | Computable |
| R35 | Premium growth | 4 | 3 | Higher relative to peers 4 | 1 | GWP / GDPI by insurer (IRDAI monthly) | no ledger key; life insurers' monthly first-year premium is in the BIE store (`bie/volumes.py:237`) | Gap |
| R36 | Interest coverage | 4 | 2 | band 2, band-unrated 2 | 1 | EBIT ÷ interest | `pnl_operating_profit`, `pnl_other_income`, `pnl_depreciation`, `pnl_interest` | Computable |
| R37 | Operating margin, 5-yr average | 4 | 3 | band-unrated 1, band 3 | 1 | OPM history | `pnl_opm` | Computable |
| R38 | Dividend payout | 4 | 0 | band-unrated 4 | 0 | dividend ÷ PAT | not checked as a ledger key | Unverified |
| R39 | Combined ratio | 3 | 3 | Lower relative to peers 3 | 1 | claims + expenses ÷ premium (NL disclosures) | no ledger key found | Gap |
| R40 | ROE, 3-yr average | 3 | 1 | band-unrated 2, band 1 | 1 | ROE history | `bs_ratio_roe_percent` [143] / computable | Computable |
| R41 | Volume growth | 3 | 3 | band 3 | 1 | reported volume | `qtr_volume_growth_yoy` [17], `volume_growth_yoy` [1] | Gap: low coverage |
| R42 | Claims ratio | 2 | 2 | Context only 2 | 1 | incurred claims ÷ earned premium | no ledger key found | Gap |
| R43 | ROA | 2 | 2 | band 2 | 1 | PAT ÷ total assets | `pnl_net_profit`, `total_assets` | Computable |
| R44 | Gross NPA | 2 | 2 | band 2 | 1 | GNPA % (bank disclosures) | `gross_npa` [13] | Gap: low coverage |
| R45 | Net NPA | 2 | 1 | band 1, band-unrated 1 | 1 | NNPA % | `net_npa` [13] | Gap: low coverage |
| R46 | NII ÷ total assets (margin proxy) | 2 | 0 | band-unrated 2 | 0 | interest earned − expended, assets | Screener bank P&L (revenue/interest) — checked only at registry level | Unverified |
| R47 | Equity ÷ assets | 2 | 0 | band-unrated 2 | 0 | net worth ÷ assets | `equity_capital`, `reserves`, `total_assets` | Computable |
| R48 | P/B per point of ROE | 2 | 0 | band-unrated 2 | 0 | P/B, ROE | `sr_book_value`, `sr_roe_percent` | Computable |
| R49 | Debt / equity | 2 | 1 | band-unrated 1, band 1 | 1 | borrowings ÷ net worth | `borrowings`, `equity_capital`, `reserves` | Computable |
| R50 | EBITDA per tonne | 2 | 0 | band-unrated 2 | 0 | EBITDA, tonnes sold | `ebitda_per_tonne` [3] | Gap: low coverage |
| R51 | Quarterly sales growth (YoY) | 2 | 0 | band-unrated 2 | 0 | quarterly sales | quarterly results ledger (not measured here) | Unverified |
| R52 | R&D, % of sales | 2 | 1 | band 1, band-unrated 1 | 1 | R&D expense | no ledger key found | Gap |
| R53 | Order book ÷ revenue | 2 | 1 | band-unrated 1, band 1 | 1 | order book | see Order book / revenue | Gap: low coverage |
| R54 | Revenue growth, latest year | 2 | 0 | band-unrated 2 | 0 | revenue FY, FY−1 | `pnl_sales` | Computable |
| R55 | VNB margin | 1 | 1 | Higher relative to peers 1 | 1 | VNB ÷ APE (insurer disclosure) | no ledger key found | Gap |
| R56 | APE growth | 1 | 1 | Higher relative to peers 1 | 1 | APE (insurer disclosure) | no ledger key found | Gap |
| R57 | Persistency | 1 | 1 | Higher relative to peers 1 | 1 | 13th/61st-month persistency (L-disclosures) | no ledger key found | Gap |
| R58 | Sales bookings | 1 | 1 | Context only 1 | 1 | pre-sales value (developer disclosure) | no ledger key found | Gap |
| R59 | Customer collections | 1 | 1 | Context only 1 | 1 | collections (developer disclosure) | no ledger key found | Gap |
| R60 | Revenue per available room | 1 | 1 | Context only 1 | 1 | RevPAR (company disclosure) | no ledger key found | Gap |
| R61 | Revenue per bed | 1 | 1 | Context only 1 | 1 | ARPOB (company disclosure) | `qtr_healthcare_arpob` [8] | Gap: low coverage |
| R62 | Net interest margin | 1 | 0 | band-unrated 1 | 0 | NIM | `nim` [52] | Partial |
| R63 | CASA ratio | 1 | 0 | band-unrated 1 | 0 | CASA % | `casa_ratio` [10] | Gap: low coverage |
| R64 | Deposit growth, 5-yr CAGR | 1 | 0 | band-unrated 1 | 0 | deposits | Screener bank balance sheet (not measured) | Unverified |
| R65 | Loan / AUM growth | 1 | 1 | band 1 | 1 | advances / AUM | Screener / disclosures (not measured) | Unverified |
| R66 | PEG | 1 | 0 | band-unrated 1 | 0 | P/E, growth | `sr_pe_ratio`, growth | Computable |

## 4. Inconsistencies inside the page itself

| ID | Finding | Evidence |
|---|---|---|
| PG-1 | Two ROCE definitions plus a provider ROCE. Business-model frameworks use "ROCE (average capital employed)" = operating income ÷ average (total assets − current liabilities); band frameworks use "ROCE" = operating profit ÷ (debt + equity), closing; and "Reported ROCE" is the provider's. | ratio_dictionary R08, R19, R01 |
| PG-2 | "Operating margin" in the band frameworks is defined as **EBITDA ÷ revenue**, while the business-model rule says reported OPM must stay separate from EBITDA margin and EBIT margin. The same word means different things in the two halves of the page. | 17 band uses (16 first-level) vs "Reported OPM" 46 uses |
| PG-3 | Synonym labels: "Order book / revenue" and "Order book ÷ revenue"; "R&D / revenue" and "R&D, % of sales"; "Working capital days" and "Reported working capital days"; "Debtor days" and "Reported receivable days"; "Asset turnover" and "Asset turnover (average assets)". A registry must merge them under one id with a basis attribute. | ratio_dictionary |
| PG-4 | "Cash conversion cycle" carries 12 different definition texts (the base formula plus model-specific caveats). The formula is the same; the caveats are framework notes. | R06 |
| PG-5 | Business-model and band frameworks overlap for the same industry (Hospitals, Vehicle manufacturers, Cement, Hotels/Hotels & resorts, Real estate/Real estate developers, Paints, Logistics, Pharmaceuticals, Chemicals, Auto components, IT services). The page implies business-model first and bands only for "industries outside the business-model framework", but states no explicit precedence. | §2 rule 5 |
| PG-6 | Curated example HITACHIEN is not an NSE symbol; Hitachi Energy India trades as POWERINDIA. | in_examples check, `stocks` table |
| PG-7 | Band frameworks list many supporting ratios with no definition and no band ("—"), e.g. Banks' NIM, CASA, deposit growth. They are context only in practice but not labelled as such. | catalogue `supporting` rows with good = fair = null |
| PG-8 | "P/E (normalised)" (earnings ex one-offs) has no stated method for identifying one-offs. | General industry and 16 others |
| PG-9 | Lender bands use "ROA (5-yr average for lenders)" while the band itself is a single-year-looking threshold; the averaging period is in the definition only. | Banks, NBFCs |

## 5. Frameworks

Each block: economics; examples; first-level and supporting ratios (definition, comparison or good/fair); valuation context; what can mislead.

### F01 · High-volume EMS (BM)

Thin unit margins can coexist with high turnover and returns on capital.

Examples (reference only): IN: DIXON, ELIN, PGEL

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F02 · High-value EMS (BM)

Complex products, engineering, product mix and cash conversion matter.

Examples (reference only): IN: KAYNES, SYRMA, AVALON, CYIENTDLM, CENTUM

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F03 · Fabless chip design (BM)

Design IP, growth, margins and research spending drive economics.

Examples (reference only): US: NVDA, AMD, QCOM

| First-level ratio | Definition | Comparison |
|---|---|---|
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F04 · Semiconductor design services (BM)

Engineering services and design contracts differ from proprietary chip product economics.

Examples (reference only): IN: MOSCHIP

| First-level ratio | Definition | Comparison |
|---|---|---|
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F05 · Discrete semiconductor devices (BM)

Device manufacturing and asset utilisation drive returns.

Examples (reference only): IN: RIR

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F06 · Semiconductor foundry (BM)

Capital-intensive capacity and capital returns matter.

Examples (reference only): US: TSM

| First-level ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F07 · Chip packaging & testing (OSAT) (BM)

Factory utilisation, throughput and returns drive economics.

Examples (reference only): US: AMKR

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F08 · Semiconductor equipment (BM)

Orders, innovation and capital returns matter.

Examples (reference only): US: ASML, AMAT, LRCX, KLAC

| First-level ratio | Definition | Comparison |
|---|---|---|
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F09 · Memory semiconductor manufacturing (BM)

Cyclical prices and capacity require through-cycle context.

Examples (reference only): US: MU

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F10 · Life insurance (BM)

Policy value, new business, retention and solvency are central.

Examples (reference only): IN: HDFCLIFE, SBILIFE, ICICIPRULI, LICI

| First-level ratio | Definition | Comparison |
|---|---|---|
| VNB margin | Value of new business divided by annualised premium equivalent. | Higher relative to peers |
| APE growth | Growth in annualised premium equivalent. | Higher relative to peers |
| Persistency | Policy persistency at a stated duration. | Higher relative to peers |
| Solvency ratio | Available solvency margin divided by required margin. | Higher relative to peers |
| ROE (average equity) | Net income / average shareholders' equity × 100; Screener.in uses equity capital plus reserves. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Premium growth | Comparable reported annual premium growth. | Higher relative to peers |

Valuation context: Price / embedded value

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold. **EV/EBITDA**: Not the appropriate primary measure for this business model. **Debt/equity**: Not the appropriate primary measure for this business model. **ROCE**: Not the appropriate primary measure for this business model.

### F11 · General insurance (BM)

Underwriting and solvency are central.

Examples (reference only): IN: ICICIGI, NIACL, GODIGIT

| First-level ratio | Definition | Comparison |
|---|---|---|
| Combined ratio | Claims plus expenses as a share of earned premiums; definition must match. | Lower relative to peers |
| Claims ratio | Incurred claims divided by earned premiums; context-dependent. | Context only |
| Premium growth | Comparable reported annual premium growth. | Higher relative to peers |
| Solvency ratio | Available solvency margin divided by required margin. | Higher relative to peers |
| ROE (average equity) | Net income / average shareholders' equity × 100; Screener.in uses equity capital plus reserves. | Higher relative to peers |

Valuation context: P/B

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold. **EV/EBITDA**: Not the appropriate primary measure for this business model. **Debt/equity**: Not the appropriate primary measure for this business model. **ROCE**: Not the appropriate primary measure for this business model.

### F12 · Health insurance (BM)

Claims experience, retention, pricing and solvency are central.

Examples (reference only): IN: NIVABUPA, STARHEALTH

| First-level ratio | Definition | Comparison |
|---|---|---|
| Claims ratio | Incurred claims divided by earned premiums; context-dependent. | Context only |
| Combined ratio | Claims plus expenses as a share of earned premiums; definition must match. | Lower relative to peers |
| Premium growth | Comparable reported annual premium growth. | Higher relative to peers |
| Solvency ratio | Available solvency margin divided by required margin. | Higher relative to peers |
| ROE (average equity) | Net income / average shareholders' equity × 100; Screener.in uses equity capital plus reserves. | Higher relative to peers |

Valuation context: P/B

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold. **EV/EBITDA**: Not the appropriate primary measure for this business model. **Debt/equity**: Not the appropriate primary measure for this business model. **ROCE**: Not the appropriate primary measure for this business model.

### F13 · Reinsurance (BM)

Risk transfer, underwriting cycles and solvency are central.

Examples (reference only): IN: GICRE

| First-level ratio | Definition | Comparison |
|---|---|---|
| Combined ratio | Claims plus expenses as a share of earned premiums; definition must match. | Lower relative to peers |
| Premium growth | Comparable reported annual premium growth. | Higher relative to peers |
| Solvency ratio | Available solvency margin divided by required margin. | Higher relative to peers |
| ROE (average equity) | Net income / average shareholders' equity × 100; Screener.in uses equity capital plus reserves. | Higher relative to peers |

Valuation context: P/B

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold. **EV/EBITDA**: Not the appropriate primary measure for this business model. **Debt/equity**: Not the appropriate primary measure for this business model. **ROCE**: Not the appropriate primary measure for this business model.

### F14 · Defence aerospace & maintenance (BM)

Long product and service cycles, orders and execution drive returns.

Examples (reference only): IN: HAL

| First-level ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F15 · Defence electronics (BM)

Design-led electronics, contracts and cash collection drive outcomes.

Examples (reference only): IN: BEL, DATAPATTNS, ASTRAMICRO

| First-level ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F16 · Defence weapons systems (BM)

Contract milestones, execution and working capital drive results.

Examples (reference only): IN: BDL

| First-level ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F17 · Defence shipbuilding (BM)

Multi-year orders, milestone receipts and execution drive returns.

Examples (reference only): IN: MAZDOCK, GRSE, COCHINSHIP

| First-level ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Operating cash flow / EBITDA | Same fiscal year operating cash flow divided by reported positive EBITDA. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F18 · Business model awaiting review (REVIEW)

The exchange industry alone does not establish a comparable business model.

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold. **EV/EBITDA**: Not the appropriate primary measure for this business model. **Debt/equity**: Not the appropriate primary measure for this business model. **ROCE**: Not the appropriate primary measure for this business model.

Notes: No generic peer rating until the business model is identified.

### F19 · Power equipment & systems (BM)

Large engineered equipment and long delivery milestones; examine orders, receivables and capital returns.

Examples (reference only): IN: BHEL, VOLTAMP, HITACHIEN

| First-level ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Milestone receivables, retention and customer advances can change cash needs. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Milestone receivables, retention and customer advances can change cash needs. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Milestone receivables, retention and customer advances can change cash needs. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F20 · Wind turbine manufacturing & projects (BM)

Turbine deliveries, manufacturing capacity, project execution and service mix drive cash.

Examples (reference only): IN: SUZLON, INOXWIND

| First-level ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare turbine/project mix and milestone collections rather than a fixed number of days. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F21 · Electrical cables & wires (BM)

Copper/aluminium prices, throughput, credit terms and product mix affect returns.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Inventory can grow with metal prices; compare stock turnover and credit terms. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Inventory can grow with metal prices; compare stock turnover and credit terms. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Inventory can grow with metal prices; compare stock turnover and credit terms. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: cables - electricals

### F22 · Industrial pumps, compressors & engines (BM)

Equipment sales, spares and installed-base servicing support returns; inventory is part of the operating model.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: compressors, pumps & diesel engines

### F23 · Castings & forgings (BM)

Tooling, capacity and customer contracts drive asset returns and cash conversion.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: castings & forgings

### F24 · Civil construction & EPC (BM)

Contract milestones, advances, retention and delayed collections matter more than a universal working-capital target.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Contract assets, retention, unbilled revenue and advances matter; compare similar contract mixes. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Contract assets, retention, unbilled revenue and advances matter; compare similar contract mixes. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Contract assets, retention, unbilled revenue and advances matter; compare similar contract mixes. | Context only |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: civil construction

### F25 · Automotive components (BM)

OEM programmes, tooling and production volumes; returns and working-capital requirements depend on the product mix.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. OEM credit terms and tooling/inventory differ by component programme. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. OEM credit terms and tooling/inventory differ by component programme. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. OEM credit terms and tooling/inventory differ by component programme. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: auto components & equipments

### F26 · Steel downstream products (BM)

Value-added fabrication/conversion, material prices and inventory funding drive economics, unlike upstream commodity steel.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: iron & steel products

### F27 · Steel production (BM)

Commodity prices, utilisation and capital intensity require multi-year rather than peak-cycle assessment.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: iron & steel

### F28 · Specialty chemicals (BM)

Product chemistry, qualification cycles, capacity additions and cash conversion differ from bulk commodity chemicals.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: specialty chemicals

### F29 · Commodity chemicals & petrochemicals (BM)

Input spreads and utilisation drive cyclical earnings; inspect margins and returns across a cycle.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: commodity chemicals · petrochemicals

### F30 · Crop protection & agrochemicals (BM)

Seasonal demand, channel inventories, credit and research make cash conversion important.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Seasonal inventory and channel credit require same-season comparisons. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Seasonal inventory and channel credit require same-season comparisons. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Seasonal inventory and channel credit require same-season comparisons. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: pesticides & agrochemicals

### F31 · Fertilizers (BM)

Feedstock, production capacity and subsidy-related receivables affect earnings and cash.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Subsidy receivables can stretch the cycle. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Subsidy receivables can stretch the cycle. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Subsidy receivables can stretch the cycle. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: fertilizers

### F32 · Packaging manufacturing (BM)

Raw-material costs, customer contracts and production throughput drive margins and cash.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: packaging

### F33 · Garments & apparel manufacturing (BM)

Product mix, seasonality, inventory and buyer credit terms drive turnover and cash.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: garments & apparels

### F34 · Textile products & materials (BM)

Materials, processing and product mix determine the operating cycle; compare similar production methods.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: other textile products

### F35 · IT consulting & services (BM)

People-based contracts, utilisation, receivables and cash conversion determine returns.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Receivable days and unbilled revenue matter more than inventory days. | Context only |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: computers - software & consulting

### F36 · Software products (BM)

Product development, recurring revenue and distribution differ from billed employee hours.

| First-level ratio | Definition | Comparison |
|---|---|---|
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: software products

### F37 · IT-enabled & business process services (BM)

Service contracts and labour utilisation; revenue and margin growth with receivable discipline.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: it enabled services · business process outsourcing (bpo)/ knowledge process outsourcing (kpo)

### F38 · Packaged food & consumer brands (BM)

Brand/distribution economics, raw-material prices and inventory turnover.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: packaged foods

### F39 · Personal care brands (BM)

Brand, distribution, repeat purchases and relatively asset-light manufacturing.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: personal care

### F40 · Breweries & distilleries (BM)

Brand mix, regulation, plant capacity and working-capital cycle determine returns.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: breweries & distilleries

### F41 · Sugar & integrated ethanol (BM)

Seasonal crushing, cane costs, inventories and diversification into ethanol require cycle context.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: sugar

### F42 · Specialty retail (BM)

Store economics, inventory turnover and supplier credit matter; negative working capital is not automatically superior.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Supplier credit and cash sales can produce negative days; check supplier dependence. | Context only |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Supplier credit and cash sales can produce negative days; check supplier dependence. | Context only |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: speciality retail

### F43 · Jewellery retail & manufacturing (BM)

Gold inventory, credit, hedging and product mix drive cash requirements; compare like formats.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Gold inventory, credit and hedging explain working-capital needs. | Context only |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Gold inventory, credit and hedging explain working-capital needs. | Context only |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: gems, jewellery and watches

### F44 · Real estate developers (BM)

Project completion, bookings, collections and debt matter; reported margin timing can be uneven.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Sales bookings | Reported contracted property sales for the fiscal year. | Context only |
| Customer collections | Reported collections for the fiscal year. | Context only |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Land and unfinished projects distort working capital; track collections and bookings. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

Valuation context: P/B

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: residential, commercial projects

### F45 · Paper & paper products (BM)

Pulp/fuel input prices, capacity and inventory create cyclical returns.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: paper & paper products

### F46 · Household appliances (BM)

Product mix, channel inventory, seasonality and manufacturing/distribution efficiency.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: household appliances

### F47 · Paints & coatings (BM)

Brand distribution, input costs and credit/inventory terms drive margins and cash.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: paints

### F48 · Pharmaceutical business mix awaiting review (REVIEW)

Branded formulations, APIs, generics and CDMO contracts do not share one benchmark. Identify the business mix first.

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold. **EV/EBITDA**: Not the appropriate primary measure for this business model. **Debt/equity**: Not the appropriate primary measure for this business model. **ROCE**: Not the appropriate primary measure for this business model.

Notes: Provisional industry mapping: pharmaceuticals No generic peer rating until the business model is identified.

### F49 · Pharmaceutical API & intermediates (BM)

Chemical processing, batch utilisation, customer approvals and working capital drive returns.

Examples (reference only): IN: DIVISLAB

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F50 · Branded / finished formulations (BM)

Product portfolio, distribution, regulatory approvals and R&D drive margins and cash.

Examples (reference only): IN: ABBOTINDIA, MANKIND, AJANTPHARM

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: P/E

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F51 · Contract research & pharmaceutical manufacturing (BM)

Customer programmes, milestone revenue and long-term manufacturing capacity drive cash.

Examples (reference only): IN: SYNGENE

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| R&D / revenue | Reported R&D / revenue; context-dependent, not a quality ranking. | Context only |
| Order book / revenue | Reported order book divided by comparable annual revenue. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

### F52 · Vehicle manufacturers (BM)

Production volume, product mix, capacity and supplier credit determine margins; finance subsidiaries need separate assessment.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: 2/3 wheelers · passenger cars & utility vehicles

### F53 · Plastic & polymer products (BM)

Polymer input costs, distribution and manufacturing throughput drive inventory and returns.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: plastic products - industrial

### F54 · Cement manufacturing (BM)

Regional pricing, fuel costs, capacity and asset returns determine outcomes.

| First-level ratio | Definition | Comparison |
|---|---|---|
| ROCE (average capital employed) | Operating income / average (total assets − current liabilities) × 100. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| EBITDA margin | Reported EBITDA / total revenue × 100; never substitutes EBIT. | Higher relative to peers |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Capacity utilisation | Reported capacity utilisation; no estimates. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Cash conversion cycle | Receivables + inventory days − payables days based on same-period data. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: cement & cement products

### F55 · Hotels & resorts (BM)

Occupancy, room rates and owned versus managed assets shape margins and cash.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Occupancy | Reported occupancy for the period; sector-specific definition and reporting scope must match. | Higher relative to peers |
| Revenue per available room | Reported revenue per available room at a stated period and property scope. | Context only |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: hotels & resorts

### F56 · Hospitals (BM)

Bed occupancy, revenue per bed and capacity ramp-up determine capital returns.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Occupancy | Reported occupancy for the period; sector-specific definition and reporting scope must match. | Higher relative to peers |
| Revenue per bed | Reported revenue per bed with stated period and scope. | Context only |
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| Reported ROCE | Provider-reported ROCE; not mixed with the separately calculated average-capital ROCE. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: hospital

### F57 · Logistics & freight services (BM)

Network density, owned versus leased assets, fuel and customer credit drive margins.

| First-level ratio | Definition | Comparison |
|---|---|---|
| Reported OPM | Provider reported OPM %, kept separate from EBIT and EBITDA margin. | Higher relative to peers |
| EBIT margin | Reported operating income / revenue; for Screener.in, operating profit less reported depreciation / revenue. | Higher relative to peers |
| Revenue growth, annual YoY | Latest fiscal-year revenue vs previous fiscal-year revenue. | Higher relative to peers |
| Operating cash flow / reported operating profit | Same-period operating cash flow divided by positive provider-reported operating profit. | Higher relative to peers |
| Asset turnover (average assets) | Total revenue / average total assets. | Higher relative to peers |

| Supporting ratio | Definition | Comparison |
|---|---|---|
| Reported working capital days | Provider-reported working capital days; compare business model, contract terms and trend, not a fixed threshold. Compare the same operating cycle and company history. | Context only |
| Reported receivable days | Provider-reported debtor days; inspect collection terms and trends. Compare the same operating cycle and company history. | Context only |

Valuation context: EV / EBITDA

What can mislead: **Generic OPM**: Never mix EBITDA and EBIT margins or use an unrelated industry threshold.

Notes: Provisional industry mapping: logistics solution provider

### F58 · Banks (BAND)

Lenders earn a thin spread on a balance sheet ~10× their equity, so returns on ASSETS, asset quality and capital matter most; debt is the raw material, not a risk signal.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROA | Net profit ÷ total assets (5-yr average for lenders): profit per rupee of balance sheet | ≥ 1.5% | ≥ 1.0% |
| ROE | Net profit ÷ shareholders' equity | ≥ 15.0% | ≥ 12.0% |
| Gross NPA | Bad loans as % of gross advances | ≤ 2.0% | ≤ 4.0% |
| Net NPA | Bad loans after provisions | ≤ 0.7% | ≤ 1.5% |
| P/B | Price ÷ book value per share | ≤ 2.00x | ≤ 3.50x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| NII ÷ total assets (margin proxy) | — | — | — |
| Net interest margin | — | — | — |
| CASA ratio | — | — | — |
| Equity ÷ assets | — | — | — |
| Deposit growth, 5-yr CAGR | — | — | — |
| P/B per point of ROE | — | — | — |
| Profit growth, 5-yr CAGR | — | — | — |
| Dividend yield | — | — | — |

Valuation context: P/B

What can mislead: **Debt / equity**: Deposits are a bank's raw material: debt/equity is always high and says nothing about risk. **Interest coverage**: Interest IS the cost of goods for a bank; coverage ratios don't apply. **EV / EBITDA**: There is no meaningful EBITDA or enterprise value for a lender. **FCF yield**: Loan growth consumes 'cash flow' by design; FCF is not a useful measure for banks.

### F59 · NBFCs & housing finance (BAND)

Like banks, but wholesale-funded: ROA, asset quality, cost of funds and capital adequacy decide value.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROA | Net profit ÷ total assets (5-yr average for lenders): profit per rupee of balance sheet | ≥ 2.5% | ≥ 1.5% |
| ROE | Net profit ÷ shareholders' equity | ≥ 16.0% | ≥ 12.0% |
| Gross NPA | Bad loans as % of gross advances | ≤ 2.5% | ≤ 4.5% |
| P/B | Price ÷ book value per share | ≤ 2.50x | ≤ 4.00x |
| Loan / AUM growth | Book growth (from filings) | ≥ 18.0% | ≥ 12.0% |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Net NPA | — | — | — |
| NII ÷ total assets (margin proxy) | — | — | — |
| Equity ÷ assets | — | — | — |
| P/B per point of ROE | — | — | — |
| Profit growth, 5-yr CAGR | — | — | — |
| Debt / equity | — | — | — |

Valuation context: P/B

What can mislead: **Interest coverage**: Interest is the main cost line for a lender, so coverage is structurally low. **EV / EBITDA**: No meaningful EBITDA for a lender. **FCF yield**: Disbursements consume cash by design.

### F60 · Insurance (BAND)

Valued on embedded value and new-business margins (not in our sources); ROE and P/B are the available first look.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROE | Net profit ÷ shareholders' equity | ≥ 15.0% | ≥ 10.0% |
| P/B | Price ÷ book value per share | ≤ 3.00x | ≤ 6.00x |
| Profit growth, 5-yr CAGR | Bottom-line growth | ≥ 15.0% | ≥ 8.0% |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Dividend yield | — | — | — |
| P/E (normalised) | — | — | — |

Valuation context: P/B

What can mislead: **Debt / equity**: Policy liabilities are not borrowings. **EV / EBITDA**: Not meaningful for insurers. **Operating margin**: Operating margin isn't defined the same way for insurers.

### F61 · Metals & mining (capital-intensive, cyclical) (BAND)

Huge fixed assets and commodity prices: judge returns through the cycle, balance-sheet strength and what you pay for the assets.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE, 5-yr average | Return on capital through a full cycle | ≥ 15.0% | ≥ 10.0% |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 1.50x | ≤ 3.00x |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 6.00x | ≤ 9.00x |
| P/B | Price ÷ book value per share | ≤ 1.50x | ≤ 2.50x |
| Interest coverage | Operating profit ÷ interest | ≥ 6.00x | ≥ 3.00x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| ROE, 3-yr average | — | — | — |
| Operating margin, 5-yr average | — | — | — |
| Margin stability (std dev, pts) | — | — | — |
| Capacity utilisation | — | — | — |
| EBITDA per tonne | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Asset turnover | — | — | — |
| Dividend yield | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: Cyclical P/E is lowest at the earnings peak and highest at the bottom: a 'cheap' P/E often means peak profits. **ROE**: A single year's ROE swings with prices; use the 3-yr average or ROCE through the cycle. **Revenue growth, latest year**: One year's growth mostly reflects commodity prices, not volume.

### F62 · Cement (BAND)

Capital-heavy, regional, cyclical pricing: returns on capital, unit economics and replacement cost of capacity.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE, 5-yr average | Return on capital through a full cycle | ≥ 14.0% | ≥ 9.0% |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 12.0x | ≤ 18.0x |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 1.50x | ≤ 3.00x |
| Operating margin, 5-yr average | Margin through a cycle | ≥ 20.0% | ≥ 14.0% |
| Capacity utilisation | Output ÷ capacity (from filings) | ≥ 75.0% | ≥ 65.0% |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| EBITDA per tonne | — | — | — |
| P/B | — | — | — |
| Margin stability (std dev, pts) | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: Earnings swing with fuel costs and prices; EV/EBITDA and EV per tonne of capacity are the trade's anchors.

### F63 · Power & utilities (BAND)

Regulated or contracted returns on large assets funded with debt: the regulated ROE, debt service and payout matter.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROE | Net profit ÷ shareholders' equity | ≥ 14.0% | ≥ 10.0% |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 4.00x | ≤ 6.00x |
| Interest coverage | Operating profit ÷ interest | ≥ 3.00x | ≥ 2.00x |
| P/B | Price ÷ book value per share | ≤ 2.00x | ≤ 3.50x |
| Dividend yield | Dividend ÷ price | ≥ 3.0% | ≥ 1.5% |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | — | — | — |
| Capacity utilisation | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| EV / EBITDA | — | — | — |

Valuation context: P/B

What can mislead: **Debt / equity**: High debt is normal for asset-backed utilities; judge it by debt service (net debt/EBITDA, coverage). **Revenue growth, latest year**: Revenue tracks fuel pass-through, not growth.

### F64 · Telecom (BAND)

Spectrum and network capex: EBITDA, leverage and pricing (ARPU) decide value.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 8.00x | ≤ 12.0x |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 2.50x | ≤ 4.00x |
| Operating margin | EBITDA ÷ revenue | ≥ 45.0% | ≥ 35.0% |
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 12.0% | ≥ 7.0% |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | — | — | — |
| Interest coverage | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: Heavy depreciation and amortisation distort earnings; use EV/EBITDA. **P/B**: Book value is mostly spectrum and network at historical cost.

### F65 · Real estate (BAND)

Project accounting makes profit lumpy: sales bookings, collections, debt and the value of land / projects matter more than P/E.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 2.00x | ≤ 4.00x |
| P/B | Price ÷ book value per share | ≤ 2.50x | ≤ 4.00x |
| ROE, 3-yr average | Smooths one-off years; better than a single year for cyclicals | ≥ 12.0% | ≥ 8.0% |
| Debt / equity | Borrowings ÷ equity | ≤ 0.50x | ≤ 1.00x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | — | — | — |
| Profit growth, 5-yr CAGR | — | — | — |
| Interest coverage | — | — | — |
| Working capital days | — | — | — |

Valuation context: P/B

What can mislead: **P/E (normalised)**: Revenue is recognised on project completion; P/E jumps around and lags bookings. **Revenue growth, latest year**: Lumpy project completions, not demand.

### F66 · IT services (BAND)

Asset-light, people-based: growth, margins and cash conversion drive value; capital is barely needed.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | Top-line growth | ≥ 12.0% | ≥ 8.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 22.0% | ≥ 16.0% |
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 30.0% | ≥ 20.0% |
| FCF ÷ profit, 5-yr | How much reported profit turns into free cash | ≥ 0.90x | ≥ 0.70x |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 25.0x | ≤ 35.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Debtor days | — | — | — |
| Dividend payout | — | — | — |
| Dividend yield | — | — | — |
| Profit growth, 5-yr CAGR | — | — | — |
| Quarterly sales growth (YoY) | — | — | — |

Valuation context: P/E (normalised)

What can mislead: **P/B**: Assets are people and contracts, not book value: P/B is always high and uninformative. **Debt / equity**: Usually debt-free; leverage ratios add nothing.

### F67 · FMCG (BAND)

Brands, distribution and pricing power: high returns on little capital, steady margins and real volume growth.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 40.0% | ≥ 25.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 20.0% | ≥ 14.0% |
| Volume growth | Growth in quantity sold, not price (from filings) | ≥ 6.0% | ≥ 3.0% |
| Cash conversion cycle | Inventory + receivable days − payable days Cash sales and supplier credit may create negative cycles; check supplier dependence. | Context only | — |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 45.0x | ≤ 60.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Margin stability (std dev, pts) | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Dividend payout | — | — | — |
| Dividend yield | — | — | — |
| Profit growth, 5-yr CAGR | — | — | — |

Valuation context: P/E (normalised)

What can mislead: **P/B**: Brands aren't on the balance sheet, so P/B looks extreme for the best companies. **Debt / equity**: Usually cash-rich; leverage ratios add little.

### F68 · Pharmaceuticals (BAND)

R&D-led: returns, margin of the product mix, US approvals and cash conversion (receivables) matter.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 20.0% | ≥ 14.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 22.0% | ≥ 16.0% |
| R&D, % of sales | Pipeline investment (from filings) | ≥ 6.0% | ≥ 3.0% |
| Debtor days | Days of sales waiting to be collected Regulatory approvals, product mix and distributor credit affect collection periods. | Context only | — |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 30.0x | ≤ 40.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| FCF ÷ profit, 5-yr | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| Net debt / EBITDA | — | — | — |
| Profit growth, 5-yr CAGR | — | — | — |
| EV / EBITDA | — | — | — |

Valuation context: P/E (normalised)

What can mislead: **P/B**: Intellectual property isn't on the balance sheet. **Revenue growth, latest year**: One-off US launches (exclusivity) inflate a single year.

### F69 · Chemicals (BAND)

Capex-led growth with cyclical pricing: returns on capital through the cycle, capacity use and balance sheet.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE, 5-yr average | Return on capital through a full cycle | ≥ 18.0% | ≥ 12.0% |
| Operating margin, 5-yr average | Margin through a cycle | ≥ 18.0% | ≥ 12.0% |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 1.50x | ≤ 3.00x |
| Capacity utilisation | Output ÷ capacity (from filings) | ≥ 80.0% | ≥ 65.0% |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 15.0x | ≤ 22.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Asset turnover | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Working capital days | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| P/E (normalised) | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: Specialty chemical earnings swing with Chinese pricing; P/E at a trough looks expensive and vice versa. **Revenue growth, latest year**: Price-driven in the short run.

### F70 · Vehicle manufacturers (BAND)

Cyclical demand on large plants: volume vs capacity, margins, cash and returns through the cycle.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Volume growth | Growth in quantity sold, not price (from filings) | ≥ 8.0% | ≥ 3.0% |
| Capacity utilisation | Output ÷ capacity (from filings) | ≥ 80.0% | ≥ 65.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 12.0% | ≥ 8.0% |
| ROCE, 5-yr average | Return on capital through a full cycle | ≥ 18.0% | ≥ 12.0% |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 12.0x | ≤ 18.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Net debt / EBITDA | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| P/E (normalised) | — | — | — |
| Cash conversion cycle | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: Cyclical: lowest at peak earnings. **Debt / equity**: Consolidated finance arms inflate debt; look at net debt of the auto business.

### F71 · Auto components (BAND)

Contract manufacturing for OEMs: returns on capital, margins, working capital and order wins.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 18.0% | ≥ 12.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 14.0% | ≥ 10.0% |
| Working capital days | Provider reported working capital days; operating cycles, customer advances and supplier terms differ. Not a fixed quality threshold. OEM payment terms, tooling and product inventory vary by component programme. | Context only | — |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 1.50x | ≤ 3.00x |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 12.0x | ≤ 18.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Order book ÷ revenue | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Capacity utilisation | — | — | — |
| P/E (normalised) | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **Revenue growth, latest year**: Follows OEM production cycles; look at multi-year growth and order wins.

### F72 · Capital goods, construction & defence (BAND)

Order-led businesses: order book cover, execution, working capital and returns.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Order book ÷ revenue | Years of revenue already won (from filings) | ≥ 3.00x | ≥ 1.50x |
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 18.0% | ≥ 12.0% |
| Working capital days | Provider reported working capital days; operating cycles, customer advances and supplier terms differ. Not a fixed quality threshold. Engineering contracts have milestones, retention and customer advances; compare equivalent project mixes. | Context only | — |
| Operating margin | EBITDA ÷ revenue | ≥ 12.0% | ≥ 8.0% |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 35.0x | ≤ 50.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | — | — | — |
| Debtor days | — | — | — |
| Net debt / EBITDA | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| EV / EBITDA | — | — | — |

Valuation context: P/E (normalised)

What can mislead: **P/B**: Engineering know-how isn't book value. **Net margin**: Mix of EPC and product businesses distorts margins across peers.

### F73 · Hospitals (BAND)

Bed capacity and how hard it works (occupancy, revenue per bed), funded by long-gestation capex.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Occupancy | Utilisation of beds / rooms (from filings) | ≥ 70.0% | ≥ 60.0% |
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 15.0% | ≥ 10.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 22.0% | ≥ 16.0% |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 1.50x | ≤ 3.00x |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 20.0x | ≤ 30.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Asset turnover | — | — | — |
| P/E (normalised) | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: New hospitals depress earnings for 3-4 years; EV/EBITDA per bed is the trade's anchor.

### F74 · Hotels (BAND)

Fixed-cost assets: occupancy and room rates (RevPAR), operating leverage and how asset-light growth is.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Occupancy | Utilisation of beds / rooms (from filings) | ≥ 70.0% | ≥ 60.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 30.0% | ≥ 20.0% |
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 14.0% | ≥ 8.0% |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 2.00x | ≤ 4.00x |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 20.0x | ≤ 30.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Asset turnover | — | — | — |
| P/E (normalised) | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: Depreciation on owned hotels distorts earnings; EV/EBITDA is the anchor.

### F75 · Retail (BAND)

Thin margins on fast-turning inventory: asset turnover, same-store growth and working capital.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 20.0% | ≥ 12.0% |
| Asset turnover | Revenue ÷ total assets: how hard assets work | ≥ 2.00x | ≥ 1.20x |
| Revenue growth, 5-yr CAGR | Top-line growth | ≥ 20.0% | ≥ 12.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 10.0% | ≥ 6.0% |
| Cash conversion cycle | Inventory + receivable days − payable days Inventory turnover and supplier terms matter; negative working capital is not automatically healthy. | Context only | — |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Net debt / EBITDA | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| P/E (normalised) | — | — | — |
| EV / EBITDA | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **Net margin**: Low by design; turnover makes the return.

### F76 · Paints (BAND)

Brand + distribution business with crude-linked costs: returns, gross / operating margin, volume vs value growth.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 35.0% | ≥ 22.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 18.0% | ≥ 13.0% |
| Volume growth | Growth in quantity sold, not price (from filings) | ≥ 8.0% | ≥ 4.0% |
| Cash conversion cycle | Inventory + receivable days − payable days Dealer credit, seasonality and inventory mix affect the cycle. | Context only | — |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 50.0x | ≤ 70.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Margin stability (std dev, pts) | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Dividend payout | — | — | — |

Valuation context: P/E (normalised)

What can mislead: **P/B**: Brand value isn't on the balance sheet.

### F77 · Logistics (BAND)

Network businesses: volume growth, asset turnover and returns on the fleet / terminals.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 15.0% | ≥ 10.0% |
| Revenue growth, 5-yr CAGR | Top-line growth | ≥ 15.0% | ≥ 8.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 15.0% | ≥ 10.0% |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 2.00x | ≤ 3.50x |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 14.0x | ≤ 20.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Asset turnover | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| Debtor days | — | — | — |
| P/E (normalised) | — | — | — |

Valuation context: EV / EBITDA

### F78 · Airlines (BAND)

Leases, fuel and fares: load factor, unit costs and lease-adjusted leverage.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Occupancy | Utilisation of beds / rooms (from filings) | ≥ 85.0% | ≥ 80.0% |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 7.00x | ≤ 10.0x |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 3.00x | ≤ 5.00x |
| Operating margin | EBITDA ÷ revenue | ≥ 15.0% | ≥ 8.0% |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/B**: Often negative or tiny equity after losses. **P/E (normalised)**: Earnings swing with fuel and currency.

### F79 · Diagnostics & healthcare services (BAND)

Asset-light networks: volume, pricing per test and very high returns on capital.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 25.0% | ≥ 15.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 25.0% | ≥ 18.0% |
| Revenue growth, 5-yr CAGR | Top-line growth | ≥ 12.0% | ≥ 7.0% |
| FCF ÷ profit, 5-yr | How much reported profit turns into free cash | ≥ 0.90x | ≥ 0.60x |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 40.0x | ≤ 55.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Debtor days | — | — | — |
| Net debt / EBITDA | — | — | — |
| EV / EBITDA | — | — | — |

Valuation context: P/E (normalised)

What can mislead: **P/B**: Brand and network aren't book value.

### F80 · Semiconductors (BAND)

Cyclical, R&D-heavy and increasingly winner-take-most: growth, gross / operating margin through the cycle, R&D intensity and cash generation.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Revenue growth, 5-yr CAGR | Top-line growth | ≥ 15.0% | ≥ 8.0% |
| Operating margin, 5-yr average | Margin through a cycle | ≥ 30.0% | ≥ 18.0% |
| ROCE, 5-yr average | Return on capital through a full cycle | ≥ 20.0% | ≥ 12.0% |
| FCF ÷ profit, 5-yr | How much reported profit turns into free cash | ≥ 0.90x | ≥ 0.70x |
| EV / EBITDA | Enterprise value ÷ operating cash earnings; fair across different debt levels | ≤ 20.0x | ≤ 30.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| R&D, % of sales | — | — | — |
| Operating margin | — | — | — |
| Net debt / EBITDA | — | — | — |
| Revenue growth, latest year | — | — | — |
| P/E (normalised) | — | — | — |
| PEG | — | — | — |

Valuation context: EV / EBITDA

What can mislead: **P/E (normalised)**: Earnings peak with the chip cycle: P/E looks cheapest at the top. **P/B**: IP and design teams aren't book value.

### F81 · Exchanges, depositories, AMCs & ratings (BAND)

Fee businesses on market activity, not lenders: volumes and assets under management drive revenue, costs are mostly fixed, so margins, returns on equity and cash decide value. No loan book, so bank ratios (NIM, NPA) don't apply.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| Operating margin | EBITDA ÷ revenue | ≥ 45.0% | ≥ 30.0% |
| ROE | Net profit ÷ shareholders' equity | ≥ 22.0% | ≥ 15.0% |
| Revenue growth, 5-yr CAGR | Top-line growth | ≥ 15.0% | ≥ 10.0% |
| Margin stability (std dev, pts) | How much operating margin swings year to year | ≤ ±5.0 pts | ≤ ±10.0 pts |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 35.0x | ≤ 50.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| Profit growth, 5-yr CAGR | — | — | — |
| Revenue growth, latest year | — | — | — |
| Quarterly sales growth (YoY) | — | — | — |
| Dividend payout | — | — | — |
| Dividend yield | — | — | — |
| FCF ÷ profit, 5-yr | — | — | — |
| ROE, 3-yr average | — | — | — |

Valuation context: P/E (normalised)

What can mislead: **Net interest margin**: There is no loan book, so net interest margin says nothing about these businesses. **Gross NPA**: No lending, so asset quality (NPA) does not apply. **P/B**: Value sits in the franchise and fee streams, not book value: P/B runs high and says little.

### F82 · General industry (BAND)

Returns on capital, margins, cash conversion, balance sheet and growth, valued on earnings.

| First-level ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE | Operating profit ÷ capital employed (debt + equity) | ≥ 18.0% | ≥ 12.0% |
| Operating margin | EBITDA ÷ revenue | ≥ 15.0% | ≥ 10.0% |
| Net debt / EBITDA | Years of operating cash earnings to repay net debt | ≤ 1.50x | ≤ 3.00x |
| FCF ÷ profit, 5-yr | How much reported profit turns into free cash | ≥ 0.80x | ≥ 0.50x |
| P/E (normalised) | Price ÷ earnings stripped of one-offs | ≤ 25.0x | ≤ 40.0x |

| Supporting ratio | Definition | Good | Fair |
|---|---|---|---|
| ROCE, 5-yr average | — | — | — |
| Revenue growth, 5-yr CAGR | — | — | — |
| Profit growth, 5-yr CAGR | — | — | — |
| Working capital days | — | — | — |
| EV / EBITDA | — | — | — |
| P/B | — | — | — |

Valuation context: P/E (normalised)

