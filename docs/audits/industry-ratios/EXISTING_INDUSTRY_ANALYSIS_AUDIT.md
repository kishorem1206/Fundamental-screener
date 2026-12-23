# Existing industry analysis audit (P2)

> **Update, 23 Dec 2026:** phases I0–I7 and I9 are built. See [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md), which also lists
> what the work proved wrong in this audit.

Read-only audit of the code on branch `tradingview-workspace` (commit c262c97, plus your uncommitted files, which were
not touched), 23 Dec 2026.
- Paths are relative to `backend/app/` unless they start with `frontend/`.
- An Explore agent swept the code; **✔** marks claims I re-checked line by line.
- Database figures come from read-only queries on production.

## 1. Summary

| Area | Today | Compared with the page's framework |
|---|---|---|
| Classification | NSE basic industry → a sector framework (the exact map targets 36 names), by exact map (`fundamental/sectors/classification_map.py`), with a keyword fallback (`sectors/registry.py:138-210`) | No business-model layer, curated map or review hold |
| Ratio evaluation | Fixed piecewise thresholds and weights for every metric (`sectors/base.py:36-68`, `:213-255`) ✔ | The page uses fixed bands only for 25 industries and peer context for 55 models |
| Sector score | Calculated (`fundamental/pipeline/orchestrator.py:1244`) ✔ but **not used in `overall`**. Scores come from `compute_scores(metrics, sector=…)` (`orchestrator.py:1411`) ✔. It is not shown in the UI (only a type field, `frontend/src/types/analysis.ts:251`) | Closer to the page's "evidence, not score" than it looks: the thresholds drive status chips, not the overall score |
| Peers | 7 different peer paths (§4) with different tiers, minimums and bases | The page has one rule set (model, basis, FY; n ≥ 4/10/20) |
| Data | Screener ledger for statements (2,613 companies; 2,609 with annual sales); sector KPIs sparse (§5) | Many first-level ratios lack inputs |
| Prompts | Generic metric sets; lender prompts name metrics they never send (§7) | Not aligned |

## 2. Sector frameworks

- **40 `sector_name` classes in 31 files** (the "34 frameworks" plus sub-types; static read, 147 distinct metric
  ids):
  - Banking;
  - Automobile and Auto Ancillaries;
  - NBFC, with Housing Finance, Microfinance and Gold Loan sub-types;
  - Insurance, IT, Pharma/Healthcare, FMCG, Consumer Durables;
  - Chemicals and Specialty Chemicals, Metals and Mining, Cement, Forest Materials, Oil & Gas;
  - Power, Renewable Energy, Utilities, Telecom, Retail, Real Estate;
  - Construction and Infrastructure, Capital Goods, Industrials, Defence;
  - Aviation, Hotels, Logistics, Services, Media, Electronics, Fintech, Textiles, Diversified, Generic.
- **Metric fields:** `SectorMetric` (`sectors/base.py:6-22`) ✔ holds name, label, weight, importance, direction, unit,
  thresholds, `available_from_yfinance`, `na_message` and `applicable_to`.
- **Direction does not drive scores:** it is carried only by the shape of the thresholds (`_piecewise`, `:36-52`) ✔.
  `metric_status` (`:55-68`) gives EXCELLENT ≥ 80, GOOD ≥ 60, FAIR ≥ 40, otherwise POOR.
- **Red flags:** 192 rules (114 HIGH, 76 MEDIUM, 2 LOW) ✔. They feed no score and no gate (`base.py:146-152`).
- **Generic** (`sectors/generic.py:10-19`) has 10 metrics and **no thresholds**, so every status is N/A and the sector
  score is None. **16 basic industries map to Generic**, among them AMCs, exchanges and depositories, ratings,
  stockbroking, investment companies, education, other financial services and offshore drilling
  (`classification_map.py:73-232`).

**Lender and insurer metric sets** (agent; spot-checked ✔ for banks):
- Banks: 19 metrics. The heavy weights are roe .20, roa .18, nim .18, gross_npa .15, plus net NPA, PCR, CASA,
  credit cost, CRAR, cost/income, slippage, P/B, P/E, sustainable growth gap and P/B-ROE premium from the house ROE
  engine (`calculations/bank_roe_engine.py:350-375`).
- NBFC: 20 metrics.
- Insurance: 13. Life and general insurers share one set, which includes the combined ratio, loss ratio, VNB margin,
  13th-month persistency and solvency.

## 3. Classification (see BUSINESS_MODEL_CLASSIFICATION_AUDIT.md)

- **Data:**
  - the basic industry and the other three levels are on `stocks`, scraped from Screener's breadcrumb, which follows
    NSE (`backend/scripts/classify_stocks_screener.py`);
  - 2,624 active stocks, 188 named basic industries, 10 stocks with none (9 null, 1 blank).
- **Sub-models:** only through `applicable_to` and `not_for` tags (pharma against hospitals; IT services against
  software products).
- **Gold Loans, Industrials, Renewable Energy and Electronics are reachable only through the keyword fallback.**
  They have no entry in the exact map.

## 4. Peer paths

| # | Path | Group | n rule | Basis and period | Feeds a score? |
|---|---|---|---|---|---|
| 1 | `fundamental/pipeline/peer_selection.py` `select_peer_candidates` | basic industry, ranked by TF-IDF on Yahoo descriptions; if < 2, the whole universe by similarity (`:65-75`); then industry; then **broad sector** (`:117-126`) ✔ | at least 2 (`:40`; the docstring says 4) ✔; capped at 6 | — | via 2 and 3 |
| 2 | Peers tab `_find_peers` (`orchestrator.py:2040-2219`) | the candidates from 1, keyed on the DB sector | rank ÷ n | peers fetched live from yfinance + NSE + Screener overrides; no FY alignment | display; peer medians merged into Sector-tab metrics (`:1271-1317`) |
| 3 | P&L peers (`calculations/pl_intelligence/peer_engine.py`) | the candidates from 1, but passed the **framework name** as the sector (`orchestrator.py:1554`) | as 2 | subject's period and basis | **Yes:** percentile-based M1 = 25% of the P&L score, which refines profitability by up to ±10 and so moves `overall` |
| 4 | `fundamental/framework/peer_stats.py` `industry_stats` | basic industry if ≥ 8, else industry; never the sector ✔ | quartiles at ≥ 8 ✔ | **consolidated-first per company and ratio** (`:86`, `:182`) ✔; 730-day staleness (`:64`) ✔; TTM OPM with annual ratios (`:51`) ✔ | display only (`frontend/src/shared/components/metrics/IndustryStats.tsx`) |
| 5 | `fundamental/framework/engine.py:42-52` (valuation) | industry if ≥ 8, else **broad sector** | ≥ 5 for the comparison | not checked | **Yes:** framework valuation score |
| 6 | `fundamental/framework/sector_rank.py` | basic industry ≥ 5, else industry; the route first limits to the broad sector (`routes/screens/framework.py:228-229`) | — | — | display |
| 7 | `fundamental/framework/decisions.py` | loads the sector as a pool, then ranks within the basic industry or industry (`sector_rank.py`); **corrected 23 Dec: not a broad-sector comparison** | — | — | decisions |

Plus segment peers in `fundamental/bie/peers.py`: by segment, top 2 by market cap.

**Percentile direction:**
- `orchestrator.py:2160-2175` ✔ treats every metric not declared `lower_is_better` (including "neutral" ones such as
  P/E and P/B) as higher-is-better when ranking.
- `ai_context.py:139-141` then describes a high P/E percentile as "valued higher". The wording is consistent, but the
  rank is labelled as a percentile, which suggests better or worse.

## 5. Ratio definitions and data

| Ratio | Main path | Other paths | Note |
|---|---|---|---|
| ROCE | Screener `bs_ratio_roce_percent`, consolidated if ≥ 2 years (`calculations/screener_roce.py`); a computed figure only where Screener publishes none (lenders), labelled as computed (`screener_metrics_override.py:185-195`) | `peer_stats`: `sr_roce_percent` | Screener's value ≈ EBIT incl. other income ÷ **average** (net worth + borrowings) for 53% of companies within 0.5 points (P6) |
| ROE | `pnl_engine.py:279-305` average equity | `peer_stats` `sr_roe_percent`; bank engine run-rate (quarterly PAT × 4 ÷ current equity); BIE year-end equity | 4 definitions |
| OPM / EBITDA margin | Screener operating profit ÷ sales, FY (`pl_intelligence/cascade.py`) | `peer_stats` `pnl_opm` TTM | OPM is labelled "EBITDA margin" in some frameworks (pharma `ebitda_margin`); not verified reported EBITDA |
| EBIT margin | cascade, operating profit − depreciation | — | excludes other income |
| Asset turnover, ROA, cash-flow ratios | **yfinance** (`calculations/screener_metrics_override.py:44-71`) | — | provider mixing within one analysis |
| OCF/EBITDA, working capital days, net debt/equity | **never computed** (`calculations/engine.py:996-1206`), although frameworks reference them (Real Estate `ocf_to_ebitda` .12; Construction `working_capital_days` .12) | — | weight silently re-normalised away |
| Interest coverage | (PBT + interest) ÷ interest (`pnl_engine.py:214-242`) | abs(EBIT ÷ interest) (`engine.py:454`) | 2 formulas |
| Revenue and PAT CAGR | Screener, then `pnl_engine`; the window **shortens silently** when history is short (`pnl_engine.py:83-91`) | — | breaks the "complete FY" rule |
| P/E | `sr_pe_ratio` | framework valuation: market cap ÷ core TTM profit | 2 definitions |
| P/B against sector | `framework/valuation.py:246-253` mixes bases | — | — |

**Metric store** (`infrastructure/database/metric_store.py`):
- the documented default basis is STANDALONE (`:61`, `:230`), but latest-value lookups try CONSOLIDATED first
  (`:247-340`);
- the latest period is `max()` on strings, so "TTM" sorts above dates (`:338`);
- there is no staleness check;
- 167 companies have their latest consolidated FY older than their latest standalone FY (P6).

**Sector KPI coverage in the ledger** (companies, production):

| KPI | Companies |
|---|---|
| Order backlog | 30 |
| Volume growth | 17 |
| Gross NPA | 13 |
| Net NPA | 13 |
| NIM | 52 |
| CASA | 10 |
| CRAR | 10 |
| PCR | 9 |
| Bed occupancy | 8 |
| ARPOB | 8 |
| Per-tonne metrics | 3 |
| Capacity utilisation | ≤ 2 |
| Insurer metrics | **0** |

- **No producer** for solvency, VNB, persistency, GWP growth, loss ratio, AUM growth or cost of borrowing.
- **BIE computes combined, claims and expense ratios as fractions** in its own store (`fundamental/bie/derive.py:146-160`).
  The insurance framework expects percentages and never reads them.
- **IRDAI:** only life insurers' monthly first-year premium is ingested, into the BIE store (`fundamental/bie/volumes.py:237-252`).
  There is no ingestion of insurers' public disclosures, and nothing reaches the insurance framework.

## 6. UI

- **`frontend/src/pages/full-analysis/tabs/SectorSection.tsx`:**
  - shows framework metrics with status chips (`:5-12`), "vs sector avg" (the peer median) and the percentile;
  - red flags are coloured red only for severity `CRITICAL` (`:132-139`) ✔, but **no rule uses CRITICAL**, so HIGH
    flags show in the same yellow as MEDIUM;
  - the sector score is not displayed.
- **`ScoresSection.tsx`:** the overall score, a weights donut and a "Sector Match: Yes/Generic" tile.
  `sector_weights` reach the UI from the class `SECTOR_WEIGHTS` (`orchestrator.py:1258`), while scoring uses
  `calculations/scoring.py:323`. Two hand-maintained weight tables.
- **`PeerSection.tsx`:** peer table and percentiles, plus `IndustryStats` (`peer_stats`). It labels ROCE as Screener's,
  while the peers' ROCE comes from the yfinance-plus-overrides path.

## 7. LLM prompts (`orchestrator.py:2420-2560`)

- **Banks:** the displayed sector metrics (**empty for real banks**, §8 F-01) plus the first 9,000 characters of
  `backend/sector_frameworks/banking.md`.
- **NBFCs and insurers:** nine generic metrics, plus text telling the model to focus on NIM, credit cost, capital adequacy, solvency and VNB
  (`orchestrator.py:2542-2543`),
  **whose values are not sent**.
- **Others:** 11 generic metrics, with no sector KPIs or thresholds.
- **Peers** via `fundamental/pipeline/ai_context.py:119-141`; `llm/ai_schema.py:222-289` `check_peer_claims` strips
  sentences that contradict the peer percentiles.
- Not opened: `llm/schemas/ai_analysis.py`.

## 8. Defects found (pre-existing; none fixed: audit only)

| ID | Severity | Defect | Evidence |
|---|---|---|---|
| F-01 | **High** | `key_metrics_for` hides all 52 lender and insurer metrics on the Sector tab, in the peer sector columns and in the bank AI prompt. Tags `bank`, `nbfc` and `insurance` never equal NSE basic industries such as "Private Sector Bank" | `sectors/base.py:144` ✔; `banking.py:57` ✔; `orchestrator.py:1186` ✔ (passes the real basic industry); 52 tags ✔ |
| F-02 | High | **Any** framework's red flag that depends on a ledger-only value never triggers in the Sector tab's `red_flags_list`, which checks the raw metrics. The separate `sector_risks` list merges the ledger values and can trigger, so the two lists can disagree | `orchestrator.py:1232-1234` ✔ against `base.py:270-276` ✔ and `orchestrator.py:1180` ✔ |
| F-03 | High | The insurance framework reads no insurer data. **Corrected 23 Dec:** solvency, combined, claims and premium figures are in the BIE store from NSE filings (6–11 insurers); only VNB and persistency have no source | `bie/derive.py:156`; ledger has 0 keys |
| F-04 | Medium | `peer_selection.py` falls back to the broad sector or the whole universe, against your like-for-like rule; so does the framework valuation | `peer_selection.py:117-126` ✔; `framework/engine.py:44-51` ✔ |
| F-05 | Medium | `peer_stats` mixes consolidated and standalone in one set, accepts 2-year-old figures and mixes TTM OPM with FY ratios | `peer_stats.py:51`, `:64`, `:86`, `:182` ✔ |
| F-06 | Medium | Metrics referenced by frameworks but never computed: `working_capital_days`, `net_debt_to_equity`, `ocf_to_ebitda`. Their weight is silently re-normalised away | `calculations/engine.py:996-1206` |
| F-07 | Medium | `metric_store` chooses "TTM" over dates by string `max()`; no staleness; default basis contradicts the lookups | `metric_store.py:61`, `:230`, `:247-340`, `:338` |
| F-08 | Medium | Insurers scored by the NBFC category scorers | `calculations/scoring.py:769` |
| F-09 | Medium | Quarterly sector KPIs are ingested after the sector stage, so the Sector tab lags one run | `pipeline/full_analysis_tasks.py:53-67`, `:93-97` |
| F-10 | Low | HIGH red flags render as yellow (UI checks only CRITICAL) | `SectorSection.tsx:132-139` ✔ |
| F-11 | Low | Two hand-kept weight tables reach the UI | `scoring.py:323`; class `SECTOR_WEIGHTS`; `orchestrator.py:1258` |
| F-12 | Low | CAGR windows shorten silently | `pnl_engine.py:83-91`; `engine.py:102-105` |
| F-13 | Low | ROE (4 definitions), interest coverage (2) and P/E (2) defined differently across paths | §5 |
| F-14 | Low | Generic framework: no thresholds, 16 industries; Capital Markets and AMC spec sections not implemented | `generic.py:10-19`; Financial Services spec §7–8 |
| F-15 | Low | Design mismatches: renewables inherit thermal PLF; ports and toll roads get EPC order-book metrics; airports get airline metrics; gold-loan has no LTV | agent §1.4 |
| F-16 | Low | `peer_selection.py` docstring says minimum 4, constant is 2 | `:40` against `:82` |
| F-17 | Medium | The sector score is computed but is neither in `overall` nor shown; only its status chips are | `orchestrator.py:1244`, `:1411` ✔ |
| F-18 | Medium | P&L peer percentiles move `overall`, through a profitability refinement capped at ±10 points | `pl_intelligence/scoring.py:65`; `score_refinement.py:33` ✔; `orchestrator.py:1758-1792` ✔ |
| F-19 | Low | Neutral metrics (P/E, P/B) are ranked as higher-is-better in peer percentiles | `orchestrator.py:2160-2175` ✔ |
| F-20 | Medium | Providers are mixed within one analysis: asset turnover, ROA and cash-flow ratios from yfinance, margins and ROE from Screener | `screener_metrics_override.py:44-71` ✔ |
| F-21 | Medium | NBFC and insurer prompts name metrics whose values are not sent | `orchestrator.py:2451-2462`, `:2542-2543` ✔ |

**Not checked:** the thresholds of every non-lender framework, point by point; 20 of the 22 sector specs, ratio by
ratio; the field lists inside each investor-presentation prompt; `llm/schemas/ai_analysis.py`.
