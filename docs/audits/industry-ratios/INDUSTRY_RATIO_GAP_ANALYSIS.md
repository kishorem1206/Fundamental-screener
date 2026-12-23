# Industry ratio gap analysis (P3)

Read-only audit, 23 Dec 2026.
- **Page side:** `appendix/framework_catalogue.json`.
- **App side:** read statically from `backend/app/fundamental/sectors/*.py`, without running the code. That is 40
  `sector_name` classes (the 34 frameworks plus sub-types such as Housing Finance, Microfinance, Gold Loans,
  Industrials, Infrastructure, Mining and Renewable Energy), 147 distinct metric ids, and the 178-entry
  `BASIC_INDUSTRY_TO_FRAMEWORK` map.
- **Routing:** a page framework reaches an app framework through the provisional basic-industry route
  (BUSINESS_MODEL_CLASSIFICATION_AUDIT §3) and the industries of the page's Indian examples. Band frameworks are
  matched by name.
- **Ratio matching:** this audit matched each page ratio to an app metric id (class C).

## 1. Headline

| Status | Frameworks | Meaning |
|---|---|---|
| Covered | 6 (all band frameworks: Banks, NBFCs, Insurance, Metals, Telecom, Airlines) | About 60% or more of first-level ratios (rounded to whole ratios) exist with the same meaning in the app framework the page framework would route to |
| Partial (mode conflict) | 4 (IT consulting, branded formulations, hotels, hospitals) | The ratios mostly exist, but the app scores them on fixed thresholds where the page uses peer context |
| Partial | 65 | Some ratios exist; others differ in definition, have no data or are missing |
| Missing: no route | 5 (fabless, foundry, OSAT, semiconductor equipment, memory) | No Indian basic industry routes there. The page's examples are US companies |
| Missing: no review status | 2 (both "awaiting review" frameworks) | The app always assigns a framework. Generic is its nearest equivalent and has no thresholds |

**Every one of the 55 business-model frameworks conflicts with the app on the evaluation mode.** The app gives
every metric a piecewise threshold, a 0–100 sub-score and a GOOD/FAIR/POOR status (`sectors/base.py:36-68`,
`:213-255`). The page forbids absolute bands for business-model peers. The conflict is narrower than it looks:
- the sector score does **not** enter `overall` (`fundamental/pipeline/orchestrator.py:1244` against `:1411`);
- but the status chips are shown on the Sector tab;
- and P&L peer percentiles *do* move `overall` through the profitability refinement
  (EXISTING_INDUSTRY_ANALYSIS_AUDIT §4, path 3).

**"Covered" for lenders is in code only.** Defect F-01 hides all bank, NBFC and insurer metrics from the Sector tab
and the AI prompt, so today the user sees none of them.

## 2. Cross-cutting gaps (all frameworks)

| ID | Gap | Page | App | Proposed handling (class D) |
|---|---|---|---|---|
| G-01 | Evaluation mode | peer context, no score (55); bands (25) | thresholds everywhere | Add a peer-context layer; keep thresholds only where a band framework applies; decide D-AR-1 |
| G-02 | Average-capital ROCE | operating income ÷ avg(TA − CL) | Screener ROCE only (your rule); current liabilities not in the ledger | Show **Reported ROCE** (Screener) as the first-level ROCE everywhere. Add average-capital ROCE only if current liabilities are ingested from NSE XBRL, and label it separately. Never replace |
| G-03 | OPM, EBIT and EBITDA | three separate measures; verified EBITDA only | `ebitda_margin` is Screener OPM (operating profit ÷ sales) under an EBITDA label in 34 of the 40 framework classes; `ebit_margin` in only 1 (IT) | Relabel as "Reported OPM" (display); add `ebit_margin` (computable for the 2,609 ledger companies with annual sales); EBITDA margin only from verified results |
| G-04 | Growth period | revenue growth = latest complete FY against the previous FY | `revenue_cagr_3y` in all 40 framework classes; windows shorten silently | Add `revenue_growth_yoy_fy`; keep the 3-year CAGR as supporting; never shorten a window |
| G-05 | Cash conversion | OCF ÷ reported operating profit (46 frameworks, all first-level) | `cfo_to_pat` (OCF ÷ PAT) in 3 of them; `ocf_to_ebitda` referenced but never computed | Add `ocf_to_op`, computable from the ledger for 2,608 companies |
| G-06 | Asset turnover | revenue ÷ average total assets (39) | `asset_turnover` in 3 frameworks, yfinance, closing assets | Compute from the Screener ledger with average assets |
| G-07 | Working capital, receivable days, CCC | provider values, **context only, never ranked** | `working_capital_days` in 8 frameworks with weights (Construction .12, Capital Goods .10) but **never computed**; `receivable_days` scored; no CCC | Read `bs_ratio_working_capital_days`, `bs_ratio_debtor_days` and `bs_ratio_cash_conversion_cycle` (2,464 companies each); show them as context; remove them from scoring only if you decide so (D-SC-1) |
| G-08 | Basis and FY matching in peers | never mixed; same FY end; complete FY | mixed per company; 2-year staleness; TTM with FY (`peer_stats.py`) | Per-basis peer sets; same FY; see P6 |
| G-09 | Peer n gates | 4 / 10 / 20 | quartiles at 8; Peers tab at ≥ 2 candidates, capped at 6 | Adopt 4 / 10 / 20 for the new layer |
| G-10 | Provisional models | descriptive only | ranks always | Status flag on every peer output |
| G-11 | Valuation | separate context | P/E, P/B and EV/EBITDA weighted inside sector scores (`pe_ratio` in 29 frameworks, `ev_to_ebitda` in 25) | Show valuation in its own block; scoring unchanged unless D-SC-2 |
| G-12 | Missing values | never rated or invented | weight re-normalised away silently, and statuses show N/A. Close to the page, but the user is not told which metrics are absent | Show "Not reported" with the reason (`na_message` exists) |
| G-13 | Review status | "awaiting review" with no peer rating | Generic framework (no thresholds) for 16 industries; catch-alls routed to real frameworks | Add a REVIEW status (P5) |

## 3. Framework matrix (82)

Columns count the page framework's **first-level** ratios:
- **Same:** present in the routed app framework with the same meaning;
- **Differs:** present but defined differently;
- **No data:** present in code, but never computed or with no producer;
- **Other framework:** the metric exists in the app, but not in that framework;
- **Missing:** not in the app at all.

| # | Page framework | Type | App framework(s) via route | Route basic industries | First-level | Same | Differs | Present, no data/never computed | In app, other framework | Missing | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F01 | High-volume EMS | BM | Consumer Durables | Consumer Electronics; Household Appliances | 8 | 2 | 3 | 0 | 3 | 0 | Partial |
| F02 | High-value EMS | BM | Capital Goods; Defence | Aerospace & Defense; Industrial Products; Other Electrical Equipment | 8 | 2 | 3 | 0 | 3 | 0 | Partial |
| F03 | Fabless chip design | BM | — | — | 4 | 0 | 0 | 0 | 4 | 0 | Missing (no route) |
| F04 | Semiconductor design services | BM | Information Technology | Computers Hardware & Equipments | 4 | 1 | 1 | 0 | 2 | 0 | Partial |
| F05 | Discrete semiconductor devices | BM | Capital Goods | Other Electrical Equipment | 8 | 2 | 3 | 0 | 3 | 0 | Partial |
| F06 | Semiconductor foundry | BM | — | — | 5 | 0 | 0 | 0 | 5 | 0 | Missing (no route) |
| F07 | Chip packaging & testing (OSAT) | BM | — | — | 8 | 0 | 0 | 0 | 8 | 0 | Missing (no route) |
| F08 | Semiconductor equipment | BM | — | — | 4 | 0 | 0 | 0 | 4 | 0 | Missing (no route) |
| F09 | Memory semiconductor manufacturing | BM | — | — | 4 | 0 | 0 | 0 | 4 | 0 | Missing (no route) |
| F10 | Life insurance | BM | Insurance | Life Insurance | 5 | 1 | 0 | 3 | 0 | 1 | Partial |
| F11 | General insurance | BM | Insurance | General Insurance | 5 | 1 | 0 | 4 | 0 | 0 | Partial |
| F12 | Health insurance | BM | Insurance | General Insurance | 5 | 1 | 0 | 4 | 0 | 0 | Partial |
| F13 | Reinsurance | BM | Insurance | General Insurance | 4 | 1 | 0 | 3 | 0 | 0 | Partial |
| F14 | Defence aerospace & maintenance | BM | Defence | Aerospace & Defense | 8 | 3 | 3 | 0 | 2 | 0 | Partial |
| F15 | Defence electronics | BM | Defence | Aerospace & Defense | 8 | 3 | 3 | 0 | 2 | 0 | Partial |
| F16 | Defence weapons systems | BM | Defence | Aerospace & Defense | 8 | 3 | 3 | 0 | 2 | 0 | Partial |
| F17 | Defence shipbuilding | BM | Capital Goods; Defence | Aerospace & Defense; Ship Building & Allied Services | 8 | 3 | 3 | 0 | 2 | 0 | Partial |
| F18 | Business model awaiting review | REVIEW | — | — | 0 | 0 | 0 | 0 | 0 | 0 | Missing (no review status in app) |
| F19 | Power equipment & systems | BM | Capital Goods | Heavy Electrical Equipment | 6 | 3 | 1 | 1 | 1 | 0 | Partial |
| F20 | Wind turbine manufacturing & projects | BM | Capital Goods | Heavy Electrical Equipment | 6 | 3 | 1 | 1 | 1 | 0 | Partial |
| F21 | Electrical cables & wires | BM | Capital Goods | Cables - Electricals | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F22 | Industrial pumps, compressors & engines | BM | Capital Goods | Compressors, Pumps & Diesel Engines | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F23 | Castings & forgings | BM | Capital Goods | Castings & Forgings | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F24 | Civil construction & EPC | BM | Construction | Civil Construction | 6 | 3 | 1 | 1 | 1 | 0 | Partial |
| F25 | Automotive components | BM | Auto Ancillaries | Auto Components & Equipments; Tyres & Rubber Products | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F26 | Steel downstream products | BM | Metals | Iron & Steel Products | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F27 | Steel production | BM | Metals | Iron & Steel; Pig Iron; Sponge Iron | 6 | 2 | 2 | 0 | 2 | 0 | Partial |
| F28 | Specialty chemicals | BM | Specialty Chemicals | Specialty Chemicals | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F29 | Commodity chemicals & petrochemicals | BM | Chemicals | Commodity Chemicals; Petrochemicals | 6 | 3 | 2 | 0 | 1 | 0 | Partial |
| F30 | Crop protection & agrochemicals | BM | Chemicals | Pesticides & Agrochemicals | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F31 | Fertilizers | BM | Chemicals | Fertilizers | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F32 | Packaging manufacturing | BM | Capital Goods | Packaging | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F33 | Garments & apparel manufacturing | BM | Textiles | Garments & Apparels | 5 | 1 | 1 | 0 | 3 | 0 | Partial |
| F34 | Textile products & materials | BM | Textiles | Other Textile Products | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F35 | IT consulting & services | BM | Information Technology | Computers - Software & Consulting | 5 | 3 | 2 | 0 | 0 | 0 | Partial (mode conflict) |
| F36 | Software products | BM | Information Technology | Software Products | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F37 | IT-enabled & business process services | BM | Information Technology; Services | Business Process Outsourcing (BPO)/ Knowledge Process Outsourcing (KPO); IT Enabled Ser… | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F38 | Packaged food & consumer brands | BM | Fast Moving Consumer Goods | Packaged Foods | 5 | 2 | 1 | 0 | 1 | 1 | Partial |
| F39 | Personal care brands | BM | Fast Moving Consumer Goods | Personal Care | 5 | 2 | 1 | 0 | 1 | 1 | Partial |
| F40 | Breweries & distilleries | BM | Fast Moving Consumer Goods | Breweries & Distilleries | 5 | 2 | 1 | 0 | 1 | 1 | Partial |
| F41 | Sugar & integrated ethanol | BM | Fast Moving Consumer Goods | Sugar | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F42 | Specialty retail | BM | Retail | Speciality Retail | 5 | 1 | 1 | 0 | 2 | 1 | Partial |
| F43 | Jewellery retail & manufacturing | BM | Consumer Durables | Gems, Jewellery And Watches | 5 | 1 | 1 | 1 | 2 | 0 | Partial |
| F44 | Real estate developers | BM | Real Estate | Residential, Commercial Projects | 5 | 2 | 1 | 0 | 2 | 0 | Partial |
| F45 | Paper & paper products | BM | Forest Materials | Paper & Paper Products | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F46 | Household appliances | BM | Consumer Durables | Household Appliances | 5 | 2 | 1 | 0 | 1 | 1 | Partial |
| F47 | Paints & coatings | BM | Chemicals | Paints | 5 | 2 | 1 | 0 | 1 | 1 | Partial |
| F48 | Pharmaceutical business mix awaiting review | REVIEW | — | — | 0 | 0 | 0 | 0 | 0 | 0 | Missing (no review status in app) |
| F49 | Pharmaceutical API & intermediates | BM | Healthcare | Pharmaceuticals | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F50 | Branded / finished formulations | BM | Healthcare | Pharmaceuticals | 5 | 3 | 1 | 0 | 1 | 0 | Partial (mode conflict) |
| F51 | Contract research & pharmaceutical manufacturing | BM | Healthcare | Healthcare Research, Analytics & Technology | 5 | 2 | 1 | 0 | 2 | 0 | Partial |
| F52 | Vehicle manufacturers | BM | Automobile; Capital Goods | 2/3 Wheelers; Commercial Vehicles; Passenger Cars & Utility Vehicles; Tractors | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F53 | Plastic & polymer products | BM | Capital Goods; Consumer Durables | Plastic Products - Consumer; Plastic Products - Industrial | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F54 | Cement manufacturing | BM | Cement | Cement & Cement Products | 6 | 3 | 2 | 0 | 1 | 0 | Partial |
| F55 | Hotels & resorts | BM | Hotels & Restaurants | Hotels & Resorts | 5 | 3 | 0 | 0 | 2 | 0 | Partial (mode conflict) |
| F56 | Hospitals | BM | Healthcare | Hospital | 5 | 4 | 0 | 0 | 1 | 0 | Partial (mode conflict) |
| F57 | Logistics & freight services | BM | Logistics | Logistics Solution Provider | 5 | 1 | 1 | 0 | 3 | 0 | Partial |
| F58 | Banks | BAND | Banks | — | 5 | 5 | 0 | 0 | 0 | 0 | Covered |
| F59 | NBFCs & housing finance | BAND | NBFCs; Housing Finance; Microfinance; Gold Loans | — | 5 | 4 | 1 | 0 | 0 | 0 | Covered |
| F60 | Insurance | BAND | Insurance | — | 3 | 2 | 1 | 0 | 0 | 0 | Covered |
| F61 | Metals & mining (capital-intensive, cyclical) | BAND | Metals; Mining | — | 5 | 3 | 0 | 0 | 1 | 1 | Covered |
| F62 | Cement | BAND | Cement | — | 5 | 2 | 0 | 0 | 1 | 2 | Partial |
| F63 | Power & utilities | BAND | Power; Renewable Energy; Utilities | — | 5 | 1 | 0 | 0 | 3 | 1 | Partial |
| F64 | Telecom | BAND | Telecom | — | 4 | 2 | 2 | 0 | 0 | 0 | Covered |
| F65 | Real estate | BAND | Real Estate | — | 4 | 1 | 0 | 0 | 2 | 1 | Partial |
| F66 | IT services | BAND | Information Technology | — | 5 | 0 | 5 | 0 | 0 | 0 | Partial |
| F67 | FMCG | BAND | Fast Moving Consumer Goods | — | 5 | 1 | 3 | 0 | 0 | 1 | Partial |
| F68 | Pharmaceuticals | BAND | Healthcare | — | 5 | 1 | 3 | 0 | 1 | 0 | Partial |
| F69 | Chemicals | BAND | Chemicals; Specialty Chemicals | — | 5 | 2 | 0 | 0 | 1 | 2 | Partial |
| F70 | Vehicle manufacturers | BAND | Automobile | — | 5 | 2 | 1 | 0 | 1 | 1 | Partial |
| F71 | Auto components | BAND | Auto Ancillaries | — | 5 | 1 | 2 | 0 | 2 | 0 | Partial |
| F72 | Capital goods, construction & defence | BAND | Capital Goods; Construction; Defence; Industrials; Infrastructure | — | 5 | 1 | 3 | 1 | 0 | 0 | Partial |
| F73 | Hospitals | BAND | Healthcare | — | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F74 | Hotels | BAND | Hotels & Restaurants | — | 5 | 2 | 2 | 0 | 1 | 0 | Partial |
| F75 | Retail | BAND | Retail | — | 5 | 0 | 3 | 0 | 1 | 1 | Partial |
| F76 | Paints | BAND | Chemicals | — | 5 | 0 | 3 | 0 | 1 | 1 | Partial |
| F77 | Logistics | BAND | Logistics | — | 5 | 0 | 3 | 0 | 2 | 0 | Partial |
| F78 | Airlines | BAND | Aviation | — | 4 | 2 | 1 | 0 | 1 | 0 | Covered |
| F79 | Diagnostics & healthcare services | BAND | Healthcare | — | 5 | 0 | 5 | 0 | 0 | 0 | Partial |
| F80 | Semiconductors | BAND | Electronics | — | 5 | 0 | 2 | 0 | 1 | 2 | Partial |
| F81 | Exchanges, depositories, AMCs & ratings | BAND | Generic | — | 5 | 1 | 2 | 0 | 1 | 1 | Partial |
| F82 | General industry | BAND | Generic | — | 5 | 0 | 3 | 0 | 2 | 0 | Partial |

**Notes on specific rows:**
- **"Operating margin" in the bands counts as *Differs*.** The page defines it as EBITDA ÷ revenue, while the app's
  `ebitda_margin` is Screener's operating profit ÷ sales (PG-2, G-03).
- **F01–F02, EMS:**
  - The basic-industry route sends high-volume EMS to Consumer Durables, and high-value EMS to Capital Goods or
    Defence.
  - Their working-capital and receivable metrics are either scored or missing; the page makes them context only.
- **F10–F13, insurers:**
  - The insurance framework names solvency, combined, loss and VNB ratios, but **no producer writes them**
    (EXISTING §5, F-03).
  - Life and general insurers share one metric set, against four page models.
- **F49–F51, pharma:** one Healthcare framework for API, formulations, CDMO and hospitals. The `applicable_to` split
  handles hospitals only.
- **F58–F60, lenders:** Covered in code, but hidden by F-01.
- **F62, F69, F80–F82:** Cement, Chemicals, Semiconductors, Exchanges/AMCs and General industry each have first-level
  band ratios missing from the routed app framework, for example ROCE 5-yr average, margin stability and dividend
  yield. Exchanges, depositories, AMCs and ratings route to Generic, which has no thresholds.

## 4. Ratio matrix (66 page labels)

How each page ratio is held in the app across the frameworks that use it. "Present" counts the frameworks where it
is held with the same or a differing meaning, or has no data. "Not in that framework" means the metric exists
elsewhere in the app.

| Page ratio | App metric | Relation | Frameworks where present (same/differs/no data) | Not in that framework | Missing |
|---|---|---|---|---|---|
| ROCE (average capital employed) | `roce` | differs | 28 | 5 | 0 |
| Reported ROCE | `roce` | same | 45 | 1 | 0 |
| EBITDA margin | `ebitda_margin` | differs | 10 | 4 | 0 |
| Reported OPM | `ebitda_margin` | same | 45 | 1 | 0 |
| Asset turnover (average assets) | `asset_turnover` | differs | 2 | 37 | 0 |
| Operating cash flow / EBITDA | `ocf_to_ebitda` | never_computed | 0 | 13 | 0 |
| Operating cash flow / reported operating profit | `cfo_to_pat` | differs | 3 | 43 | 0 |
| Revenue growth, annual YoY | `revenue_cagr_3y` | differs | 40 | 5 | 0 |
| Reported working capital days | `working_capital_days` | never_computed | 13 | 21 | 0 |
| Cash conversion cycle | — | none | 0 | 0 | 37 |
| EBIT margin | `ebit_margin` | same | 4 | 12 | 0 |
| Order book / revenue | `order_book_to_revenue` | same | 8 | 2 | 0 |
| R&D / revenue | `rd_to_revenue_pct` | same | 5 | 4 | 0 |
| Capacity utilisation | `capacity_utilization`, `utilization_rate`, `utilization_pct`, `plf`, `plf_load_factor`, `occupancy_rate`, `asset_utilization` | same | 15 | 11 | 0 |
| VNB margin | `vnb_margin` | no_data | 1 | 0 | 0 |
| APE growth | — | none | 0 | 0 | 1 |
| Persistency | `persistency_13m` | no_data | 1 | 0 | 0 |
| Solvency ratio | `solvency_ratio` | no_data | 4 | 0 | 0 |
| ROE (average equity) | `roe` | same | 4 | 0 | 0 |
| Premium growth | `gwp_growth` | no_data | 4 | 0 | 0 |
| Combined ratio | `combined_ratio` | no_data | 3 | 0 | 0 |
| Claims ratio | `loss_ratio` | no_data | 2 | 0 | 0 |
| Reported receivable days | `receivable_days` | same | 4 | 23 | 0 |
| Sales bookings | `pre_sales_value` | same | 1 | 0 | 0 |
| Customer collections | `collections_growth_yoy` | differs | 1 | 0 | 0 |
| Occupancy | `occupancy_rate`, `bed_occupancy_pct` | same | 4 | 1 | 0 |
| Revenue per available room | `revpar` | same | 1 | 0 | 0 |
| Revenue per bed | `arpob` | same | 1 | 0 | 0 |
| ROA | `roa` | same | 2 | 0 | 0 |
| ROE | `roe` | same | 4 | 1 | 0 |
| Gross NPA | `gross_npa` | same | 2 | 0 | 0 |
| Net NPA | `net_npa` | same | 2 | 0 | 0 |
| P/B | `pb_ratio` | same | 4 | 4 | 0 |
| NII ÷ total assets (margin proxy) | — | none | 0 | 0 | 2 |
| Net interest margin | `nim` | same | 1 | 0 | 0 |
| CASA ratio | `casa_ratio` | same | 1 | 0 | 0 |
| Equity ÷ assets | — | none | 0 | 0 | 2 |
| Deposit growth, 5-yr CAGR | — | none | 0 | 0 | 1 |
| P/B per point of ROE | `pb_roe_premium_pct` | differs | 2 | 0 | 0 |
| Profit growth, 5-yr CAGR | `pat_cagr_3y` | differs | 6 | 3 | 0 |
| Dividend yield | — | none | 0 | 0 | 7 |
| Loan / AUM growth | `aum_growth_3y` | differs | 1 | 0 | 0 |
| Debt / equity | `debt_to_equity` | same | 2 | 0 | 0 |
| P/E (normalised) | `pe_ratio` | differs | 15 | 2 | 0 |
| ROCE, 5-yr average | — | none | 0 | 0 | 6 |
| Net debt / EBITDA | `net_debt_to_ebitda` | same | 5 | 13 | 0 |
| EV / EBITDA | `ev_to_ebitda` | same | 12 | 5 | 0 |
| Interest coverage | `interest_coverage` | same | 0 | 4 | 0 |
| ROE, 3-yr average | — | none | 0 | 0 | 3 |
| Operating margin, 5-yr average | — | none | 0 | 0 | 4 |
| Margin stability (std dev, pts) | — | none | 0 | 0 | 5 |
| EBITDA per tonne | `ebitda_per_tonne` | same | 2 | 0 | 0 |
| FCF ÷ profit, 5-yr | `fcf_to_pat` | differs | 20 | 1 | 0 |
| Asset turnover | `asset_turnover` | differs | 0 | 6 | 0 |
| Revenue growth, 5-yr CAGR | `revenue_cagr_3y` | differs | 21 | 0 | 0 |
| ROCE | `roce` | differs | 14 | 0 | 0 |
| Operating margin | `ebitda_margin` | differs | 17 | 0 | 0 |
| Working capital days | `working_capital_days` | never_computed | 1 | 4 | 0 |
| Debtor days | `receivable_days` | same | 2 | 3 | 0 |
| Dividend payout | — | none | 0 | 0 | 4 |
| Quarterly sales growth (YoY) | — | none | 0 | 0 | 2 |
| Volume growth | `volume_growth_yoy`, `production_volume_growth` | same | 2 | 1 | 0 |
| R&D, % of sales | `rd_to_revenue_pct` | same | 1 | 1 | 0 |
| Order book ÷ revenue | `order_book_to_revenue` | same | 1 | 1 | 0 |
| Revenue growth, latest year | `revenue_cagr_3y` | differs | 2 | 0 | 0 |
| PEG | — | none | 0 | 0 | 1 |

**Recommendations per ratio** (class D):

| Recommendation | Ratios |
|---|---|
| **Add, computable from the existing ledger** | EBIT margin; revenue growth YoY (FY); OCF ÷ operating profit; asset turnover (average assets); ROE (average equity) where missing; ROA; equity ÷ assets; interest coverage (one formula); ROCE 5-yr average (from Screener annual ROCE); margin stability; 5-yr operating margin average; dividend yield (`sr_dividend_yield`); working capital days, receivable days and CCC (provider, context only) |
| **Add, needs new ingestion** | verified EBITDA (for EBITDA margin and OCF/EBITDA); current liabilities (for average-capital ROCE); R&D; insurer disclosures (solvency, VNB, APE, persistency, combined and claims ratios); capacity utilisation; order book beyond 30 companies; hotel occupancy and RevPAR; real-estate bookings and collections; CASA and NIM beyond the current 10–52 banks |
| **Keep, relabel** | `ebitda_margin` → "Reported OPM (Screener)"; `pe_ratio` → "P/E (reported, not normalised)" |
| **Do not adopt as stated** | "P/E (normalised)": the page gives no method for removing one-offs, so adopting it would mean choosing one (decision D-RA-1) |
