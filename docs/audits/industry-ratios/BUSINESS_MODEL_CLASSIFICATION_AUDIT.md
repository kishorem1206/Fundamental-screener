# Business-model classification audit (P5)

Read-only audit, 23 Dec 2026. Data: the production `stocks` table and `fa_metric_data_points`, read in read-only
transactions. Examples come from the reference page and are used as reference data, not recommendations. Every mapping
proposed here is class **D (proposed)** until you approve it.

## 1. What the app does today

- **One label per company:** the NSE four-level taxonomy (macro sector → sector → industry → basic industry), held in
  `stocks.sector / industry / basic_industry / macro_sector`. **2,624 active stocks; 2,614 have a basic industry; 188
  named basic industries, 61 industries and 24 sectors are in use.**
- **Framework choice:**
  - `backend/app/fundamental/sectors/classification_map.py` maps each basic industry exactly to one of the 34
    sector frameworks (178 combinations audited on 2026-09-16);
  - `backend/app/fundamental/sectors/registry.py` falls back to keyword matching for text the map has not seen;
  - sub-models exist only as `applicable_to` filters on metrics (for example pharma against hospitals), set out in
    `sectors/base.py` `key_metrics_for`.
- **No business-model layer:** there is no curated company-to-model map, no secondary model, no segment mix, no
  "provisional" status and no review hold. The one per-company signal is `StockBusinessProfile`, a Yahoo business
  description used only for TF-IDF peer similarity (`backend/app/fundamental/pipeline/business_similarity.py`). Yahoo
  is not an NSE or filing source.
- **The frameworks are sector-level:** a company inherits its basic industry's sector framework and its fixed
  thresholds, whatever its own business model.

## 2. Does NSE's basic industry identify the page's business models?

The test uses the page's 38 Indian curated examples, which cover 17 of the 55 business models. Each is looked up in
`stocks`.

| Page model | Symbol | NSE basic industry | NSE industry | NSE sector |
|---|---|---|---|---|
| Branded / finished formulations | ABBOTINDIA | Pharmaceuticals | Pharmaceuticals & Biotechnology | Healthcare |
| Branded / finished formulations | AJANTPHARM | Pharmaceuticals | Pharmaceuticals & Biotechnology | Healthcare |
| Branded / finished formulations | MANKIND | Pharmaceuticals | Pharmaceuticals & Biotechnology | Healthcare |
| Contract research & pharmaceutical manufacturing | SYNGENE | Healthcare Research, Analytics & Technology | Healthcare Services | Healthcare |
| Defence aerospace & maintenance | HAL | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| Defence electronics | ASTRAMICRO | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| Defence electronics | BEL | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| Defence electronics | DATAPATTNS | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| Defence shipbuilding | COCHINSHIP | Ship Building & Allied Services | Industrial Manufacturing | Capital Goods |
| Defence shipbuilding | GRSE | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| Defence shipbuilding | MAZDOCK | Ship Building & Allied Services | Industrial Manufacturing | Capital Goods |
| Defence weapons systems | BDL | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| Discrete semiconductor devices | RIR | Other Electrical Equipment | Electrical Equipment | Capital Goods |
| General insurance | GODIGIT | General Insurance | Insurance | Financial Services |
| General insurance | ICICIGI | General Insurance | Insurance | Financial Services |
| General insurance | NIACL | General Insurance | Insurance | Financial Services |
| Health insurance | NIVABUPA | General Insurance | Insurance | Financial Services |
| Health insurance | STARHEALTH | General Insurance | Insurance | Financial Services |
| High-value EMS | AVALON | Other Electrical Equipment | Electrical Equipment | Capital Goods |
| High-value EMS | CENTUM | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| High-value EMS | CYIENTDLM | Aerospace & Defense | Aerospace & Defense | Capital Goods |
| High-value EMS | KAYNES | Industrial Products | Industrial Manufacturing | Capital Goods |
| High-value EMS | SYRMA | Industrial Products | Industrial Manufacturing | Capital Goods |
| High-volume EMS | DIXON | Consumer Electronics | Consumer Durables | Consumer Durables |
| High-volume EMS | ELIN | Household Appliances | Consumer Durables | Consumer Durables |
| High-volume EMS | PGEL | Consumer Electronics | Consumer Durables | Consumer Durables |
| Life insurance | HDFCLIFE | Life Insurance | Insurance | Financial Services |
| Life insurance | ICICIPRULI | Life Insurance | Insurance | Financial Services |
| Life insurance | LICI | Life Insurance | Insurance | Financial Services |
| Life insurance | SBILIFE | Life Insurance | Insurance | Financial Services |
| Pharmaceutical API & intermediates | DIVISLAB | Pharmaceuticals | Pharmaceuticals & Biotechnology | Healthcare |
| Power equipment & systems | BHEL | Heavy Electrical Equipment | Electrical Equipment | Capital Goods |
| Power equipment & systems | HITACHIEN | NOT IN APP |  |  |
| Power equipment & systems | VOLTAMP | Heavy Electrical Equipment | Electrical Equipment | Capital Goods |
| Reinsurance | GICRE | General Insurance | Insurance | Financial Services |
| Semiconductor design services | MOSCHIP | Computers Hardware & Equipments | IT - Hardware | Information Technology |
| Wind turbine manufacturing & projects | INOXWIND | Heavy Electrical Equipment | Electrical Equipment | Capital Goods |
| Wind turbine manufacturing & projects | SUZLON | Heavy Electrical Equipment | Electrical Equipment | Capital Goods |

**Findings:**

| ID | Finding | Effect |
|---|---|---|
| CL-1 | **EMS is invisible in NSE's taxonomy.** The 8 EMS examples sit in **5 basic industries**: Consumer Electronics, Household Appliances, Other Electrical Equipment, Aerospace & Defense and Industrial Products. | Basic industry cannot route to either EMS model. It needs a curated map or a description-based rule. |
| CL-2 | **Aerospace & Defense (26 stocks) mixes 4 defence models and EMS.** HAL is aerospace and maintenance; BEL, DATAPATTNS and ASTRAMICRO are electronics; BDL is weapons; GRSE is a shipbuilder; CENTUM and CYIENTDLM are high-value EMS. GRSE is in Aerospace & Defense while MAZDOCK and COCHINSHIP are in Ship Building & Allied Services. | One basic industry would produce an unlike peer set. |
| CL-3 | **Non-life insurance is one basic industry.** General Insurance (6 stocks) holds the general (ICICIGI, NIACL, GODIGIT), health (STARHEALTH, NIVABUPA) and reinsurance (GICRE) models. | Each model has fewer than 4 listed companies. Medians are not possible for health insurance or reinsurance, even in principle. |
| CL-4 | **Pharmaceuticals (130 stocks) is one basic industry** for API, branded formulations and CDMO. SYNGENE is under Healthcare Research, Analytics & Technology. | This is why the page has "Pharmaceutical business mix awaiting review". The segment or product mix must decide. |
| CL-5 | **There is no semiconductor basic industry.** MOSCHIP is in Computers Hardware & Equipments and RIR in Other Electrical Equipment. Five of the seven semiconductor models have only US examples. | Indian peer groups for most semiconductor models will have fewer than 4 companies. Treat them as *review* or *descriptive only*. |
| CL-6 | **Heavy Electrical Equipment (38 stocks)** mixes power equipment (BHEL, VOLTAMP, POWERINDIA) and wind turbines (SUZLON, INOXWIND). | A split is needed. |
| CL-7 | The page's example **HITACHIEN is not an NSE symbol**. Hitachi Energy India is `POWERINDIA` in `stocks`. | A curated map must key on ISIN, not on a symbol taken from a third party. |
| CL-8 | **Catch-all basic industries:** Industrial Products (78), Diversified Commercial Services (40), Trading & Distributors (30), Other Industrial Products (15), Investment Company (38), Holding Company (14), Other Financial Services (24). | Hold these for review rather than force a model. |
| CL-9 | **10 active stocks have no basic industry** (9 null, 1 blank). | They go to review. |
| CL-10 | **35 of the 55 models have a clean provisional route; 20 do not** (§3). | The 20 need curated or evidence-based classification. |

**Conclusion:** basic industry can serve as a **provisional** route for 35 of the 55 business models (§3), which is the
page's own rule: an industry classification gives a provisional model. For the other 20 models it cannot: EMS (2),
non-life insurance (3), defence except shipbuilding (3), semiconductors (7), power equipment, wind turbines and
pharma (3). Those 20 need a curated or evidence-based classification.

## 3. Proposed provisional route and the peer counts it would give

The route was built for this audit (class D). The counts are companies with a **complete FY ending 31 Mar 2026**,
consolidated and standalone counted separately because they are never mixed. The peer-statistics column applies the
page's rule (4 for a median, 10 for quartiles, 20 for P10/P90) to the consolidated count. By
construction every counted company has a March year end. By latest annual statement, 2,583 companies end in March, 21 in
December, 2 in June and 2 in September. The other 25 have to be left out of a March peer set. The counts are
companies with annual sales; the count for a single ratio can be lower, and the 4/10/20 rule applies **per ratio**.

| Route | Model / band | Active stocks | FY26 consolidated | FY26 standalone | Peer statistics allowed (consolidated) | Basic industries |
|---|---|---|---|---|---|---|
| BAND | Airlines | 5 | 2 | 4 | <4: no median | Airline (5) |
| BAND | Banks | 41 | 23 | 41 | 20+: P10/P90 | Other Bank (9); Private Sector Bank (20); Public Sector Bank (12) |
| BAND | Diagnostics & healthcare services | 11 | 10 | 11 | 10-19: quartiles | Healthcare Service Provider (11) |
| BAND | Exchanges, depositories, AMCs & ratings | 17 | 15 | 17 | 10-19: quartiles | Asset Management Company (9); Depositories, Clearing Houses and Other Intermediaries (3); Exchange and Data Platform (3); Ratings (2) |
| BAND | Metals & mining | 38 | 31 | 37 | 20+: P10/P90 | Aluminium (8); Coal (4); Copper (3); Diversified Metals (5); Ferro & Silica Manganese (4); Industrial Minerals (11); Precious Metals (2); Zinc (1) |
| BAND | NBFCs & housing finance | 101 | 68 | 101 | 20+: P10/P90 | Financial Institution (7); Housing Finance Company (14); Microfinance Institutions (5); Non Banking Financial Company (NBFC) (75) |
| BAND | Power & utilities | 40 | 37 | 40 | 20+: P10/P90 | Integrated Power Utilities (6); Power Distribution (1); Power Generation (28); Power Trading (1); Power - Transmission (4) |
| BAND | Retail | 22 | 19 | 21 | 10-19: quartiles | Diversified Retail (9); E-Retail/ E-Commerce (11); Pharmacy Retail (2) |
| BAND | Telecom | 17 | 12 | 17 | 10-19: quartiles | Other Telecom Services (5); Telecom - Cellular & Fixed line services (7); Telecom - Infrastructure (5) |
| BM | ? (EMS / discrete semis / other: split needed) | 36 | 33 | 36 | 20+: P10/P90 | Other Electrical Equipment (36) |
| BM | ? (catch-all: EMS and others; review) | 78 | 60 | 76 | 20+: P10/P90 | Industrial Products (78) |
| BM | ? (semiconductor design services / hardware: review) | 10 | 9 | 10 | 4-9: median only | Computers Hardware & Equipments (10) |
| BM | ? Contract research & manufacturing (review) | 7 | 6 | 7 | 4-9: median only | Healthcare Research, Analytics & Technology (7) |
| BM | ? Defence (4 models) or High-value EMS (split needed) | 26 | 23 | 26 | 20+: P10/P90 | Aerospace & Defense (26) |
| BM | ? General / Health / Reinsurance (split needed) | 6 | 2 | 6 | <4: no median | General Insurance (6) |
| BM | ? High-volume EMS or consumer-electronics brand (split needed) | 12 | 9 | 12 | 4-9: median only | Consumer Electronics (12) |
| BM | ? Pharmaceutical business mix awaiting review | 130 | 103 | 128 | 20+: P10/P90 | Pharmaceuticals (130) |
| BM | ? Power equipment & systems or Wind turbines (split needed) | 38 | 25 | 35 | 20+: P10/P90 | Heavy Electrical Equipment (38) |
| BM | Automotive components | 109 | 86 | 106 | 20+: P10/P90 | Auto Components & Equipments (100); Tyres & Rubber Products (9) |
| BM | Breweries & distilleries | 16 | 15 | 16 | 10-19: quartiles | Breweries & Distilleries (16) |
| BM | Castings & forgings | 12 | 7 | 12 | 4-9: median only | Castings & Forgings (12) |
| BM | Cement manufacturing | 33 | 26 | 33 | 20+: P10/P90 | Cement & Cement Products (33) |
| BM | Civil construction & EPC | 95 | 83 | 95 | 20+: P10/P90 | Civil Construction (95) |
| BM | Commodity chemicals & petrochemicals | 39 | 29 | 38 | 20+: P10/P90 | Commodity Chemicals (29); Petrochemicals (10) |
| BM | Crop protection & agrochemicals | 23 | 20 | 23 | 20+: P10/P90 | Pesticides & Agrochemicals (23) |
| BM | Defence shipbuilding (commercial yards need review) | 4 | 4 | 4 | 4-9: median only | Ship Building & Allied Services (4) |
| BM | Electrical cables & wires | 15 | 10 | 15 | 10-19: quartiles | Cables - Electricals (15) |
| BM | Fertilizers | 20 | 13 | 20 | 10-19: quartiles | Fertilizers (20) |
| BM | Garments & apparel manufacturing | 34 | 19 | 34 | 10-19: quartiles | Garments & Apparels (34) |
| BM | Hospitals | 25 | 19 | 25 | 10-19: quartiles | Hospital (25) |
| BM | Hotels & resorts | 40 | 30 | 40 | 20+: P10/P90 | Hotels & Resorts (40) |
| BM | Household appliances | 21 | 16 | 21 | 10-19: quartiles | Household Appliances (21) |
| BM | IT consulting & services | 54 | 50 | 52 | 20+: P10/P90 | Computers - Software & Consulting (54) |
| BM | IT-enabled & business process services | 63 | 59 | 62 | 20+: P10/P90 | Business Process Outsourcing (BPO)/ Knowledge Process Outsourcing (KPO) (7); IT Enabled Services (56) |
| BM | Industrial pumps, compressors & engines | 14 | 11 | 13 | 10-19: quartiles | Compressors, Pumps & Diesel Engines (14) |
| BM | Jewellery retail & manufacturing | 41 | 23 | 41 | 20+: P10/P90 | Gems, Jewellery And Watches (41) |
| BM | Life insurance | 6 | 4 | 6 | 4-9: median only | Life Insurance (6) |
| BM | Logistics & freight services | 37 | 32 | 37 | 20+: P10/P90 | Logistics Solution Provider (37) |
| BM | Packaged food & consumer brands | 19 | 12 | 19 | 10-19: quartiles | Packaged Foods (19) |
| BM | Packaging manufacturing | 36 | 28 | 35 | 20+: P10/P90 | Packaging (36) |
| BM | Paints & coatings | 8 | 8 | 8 | 4-9: median only | Paints (8) |
| BM | Paper & paper products | 21 | 6 | 21 | 4-9: median only | Paper & Paper Products (21) |
| BM | Personal care brands | 11 | 8 | 11 | 4-9: median only | Personal Care (11) |
| BM | Plastic & polymer products | 33 | 23 | 32 | 20+: P10/P90 | Plastic Products - Consumer (9); Plastic Products - Industrial (24) |
| BM | Real estate developers | 87 | 79 | 84 | 20+: P10/P90 | Residential, Commercial Projects (87) |
| BM | Software products | 17 | 17 | 17 | 10-19: quartiles | Software Products (17) |
| BM | Specialty chemicals | 76 | 58 | 74 | 20+: P10/P90 | Specialty Chemicals (76) |
| BM | Specialty retail | 18 | 12 | 18 | 10-19: quartiles | Speciality Retail (18) |
| BM | Steel downstream products | 68 | 45 | 68 | 20+: P10/P90 | Iron & Steel Products (68) |
| BM | Steel production | 18 | 12 | 18 | 10-19: quartiles | Iron & Steel (13); Pig Iron (1); Sponge Iron (4) |
| BM | Sugar & integrated ethanol | 27 | 14 | 27 | 10-19: quartiles | Sugar (27) |
| BM | Textile products & materials | 105 | 67 | 105 | 20+: P10/P90 | Other Textile Products (105) |
| BM | Vehicle manufacturers | 21 | 20 | 21 | 20+: P10/P90 | 2/3 Wheelers (8); Commercial Vehicles (4); Passenger Cars & Utility Vehicles (7); Tractors (2) |
| GENERAL | General industry (band) or review | 723 | 579 | 703 | 20+: P10/P90 | 103 named basic industries plus 10 unclassified stocks, listed in §5 |

Rows marked `?` need a split or review before any peer statistic is shown. "GENERAL" means that no business-model
framework fits. Those 103 named basic industries (§5) take the page's *General industry* band or are held for review,
as do the 10 stocks with no basic industry.

**Small groups even with a clean route:**
- Life insurance: 4 consolidated, median only.
- Paints: 8.
- Personal care: 8.
- Castings: 7.
- Paper: **6 consolidated against 21 standalone**. Basis decides the peer set.
- Airlines: 2 consolidated.
- General insurance: 2.

## 4. Proposed hierarchy and statuses

```
Company (ISIN)
 ├─ Primary business model     (one of the 55, or REVIEW)
 ├─ Secondary business model   (optional; e.g. a CDMO arm, a defence-electronics EMS arm)
 ├─ NSE basic industry  → industry → sector → macro sector   (unchanged, from NSE)
 └─ Classification record: status, method, evidence, approved_by, approved_at, valid_from
```

| Status | How it is reached | What may be shown |
|---|---|---|
| **CURATED** | You approve the model for this ISIN, with evidence | Peer medians, quartiles and percentiles, subject to the peer counts |
| **PROVISIONAL** | The basic-industry route in §3, with no conflicting evidence | **Descriptive statistics only, no ranking.** This is the page's rule |
| **REVIEW** | A `?` route, a catch-all industry, no basic industry, or conflicting evidence | No peer rating. Show the reported figures only. This is the page's "Business model awaiting review" |

**Evidence, in order of preference.** All of it is official or the company's own, keeping to the NSE-first rule.
1. **BRSR Section A, "Details of business activities (accounting for 90% of the turnover)"** and "Products/services
   sold (accounting for 90% of turnover)", with NIC codes and % of turnover. These cover the top 1,000 companies, and
   the app already parses these turnover shares and NIC codes from the BRSR XBRL
   (`backend/app/fundamental/bie/brsr_extract.py:90-104`). It is the best automatic signal for
   the primary and secondary model.
2. **Ind AS 108 operating segments** in the annual report and the NSE XBRL results, with segment revenue share.
3. **The company's annual report and investor presentation** (product mix: API against formulations, defence against
   civil, EMS box build against PCBA).
4. **NSE basic industry**: the provisional route only.
5. The Yahoo description is a hint for review, never decisive.

**Rules to decide before building (decisions D-CL-1 to D-CL-4 in the summary):**
- **Primary model threshold.** The page states no figure. NSE's own rule (NSE Indices classification guideline, July
  2023; SOURCE_VERIFICATION_REGISTER §3) is:
  - a company belongs to the segment with **more than 50% of revenue**, from the audited consolidated annual report;
  - it is "Diversified" if no segment exceeds 50% and two or more each reach at least 20%, or if none exceeds 20%.

  The recommendation is to use the same rule for the primary business model (class A for the method). Where it gives
  "Diversified", the company goes to REVIEW.
- **Secondary model:** for example ≥ 20% of revenue. It is shown, but not used for peers.
- **Re-check cadence:** once a year after the annual report (BRSR), or on a corporate action (demerger, merger).
- **Curated map key:** ISIN, with the symbol only for display (CL-7).

## 5. Basic industries with no business-model route (go to General band or review)

Diversified Commercial Services (40); Investment Company (38); Stockbroking & Allied (31); Trading & Distributors (30); Other Agricultural Products (25); Other Financial Services (24); Tea & Coffee (19); Other Industrial Products (15); Edible Oil (14); Education (14); Holding Company (14); Road AssetsToll, Annuity, Hybrid-Annuity (14); TV Broadcasting & Software Production (13); Media & Entertainment (12); Dyes And Pigments (11); Furniture, Home Furnishing (11); Aluminium, Copper & Zinc Products (10); Dairy Products (10); Electrodes & Refractories (10); Film Production, Distribution & Exhibition (10); Financial Technology (Fintech) (10); Plywood Boards/ Laminates (10); Medical Equipment & Supplies (9); (none) (9); Restaurants (9); Ceramics (8); Footwear (8); Leather And Leather Products (8); Rubber (8); Telecom - Equipment & Accessories (8); Tour, Travel Related Services (8); Abrasives & Bearings (7); Diversified (7); Granites & Marbles (7); LPG/CNG/PNG/LNG Supplier (7); Lubricants (7); Oil Exploration & Production (7); Other Food Products (7); Refineries & Marketing (7); Trading - Metals (7); Animal Feed (6); Internet & Catalogue Retail (6); Other Construction Materials (6); Real Estate Investment Trusts (REITs) (6); Shipping (6); Stationary (6); Trading - Textile Products (6); Waste Management (6); Water Supply & Management (6); Advertising & Media Agencies (5); Construction Vehicles (5); Diversified FMCG (5); E-Learning (5); Offshore Support Solution Drilling (5); Print Media (5); Amusement Parks/ Other Recreation (4); Cigarettes & Tobacco Products (4); Consulting Services (4); Electronic Media (4); Household Products (4); Houseware (4); Industrial Gases (4); Port & Port services (4); Printing & Publication (4); Seafood (4); Trading - Chemicals (4); Auto Dealer (3); Biotechnology (3); Explosives (3); Glass - Industrial (3); Meat Products including Poultry (3); Oil Equipment & Services (3); Railway Wagons (3); Trading - Minerals (3); Airport & Airport services (2); Carbon Black (2); Dealers-Commercial Vehicles, Tractors, Construction Vehicles (2); Digital Entertainment (2); Diversified consumer products (2); Dredging (2); Financial Products Distributor (2); Jute & Jute Products (2); Oil Storage & Transportation (2); Other Capital Market related Services (2); Other Consumer Services (2); Printing Inks (2); Real Estate related services (2); Sanitary Ware (2); Trading - Auto components (2); Transport Related Services (2); Wellness (2);  (1) [blank basic industry]; Cycles (1); Data Processing Services (1); Distributors (1); Forest Products (1); Gas Transmission/Marketing (1); Glass - Consumer (1); Insurance Distributors (1); Leisure Products (1); Other Beverages (1); Road Transport (1); Trading - Coal (1); Trading - Gas (1); Web based media and service (1)

## 6. What must not change

- NSE's taxonomy stays the source of `sector`, `industry` and `basic_industry` (NSE first).
- The business-model label is an **added layer**. It does not replace the 34 sector frameworks or their scores
  unless you decide that later (see the roadmap).
- Peers stay like for like: business model, then basic industry, then industry, **never the broad sector**.
