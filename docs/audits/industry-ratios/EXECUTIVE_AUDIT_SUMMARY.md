# Executive audit summary: industry-wise ratio framework

> **Update, 23 Dec 2026:** phases I0–I7 and I9 are built. See [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md), which also lists
> what the work proved wrong in this audit.

**Question.** How should the screener analyse each company with ratios that fit its business model, measured against
Mindful Finance's "Ratios by industry" framework (engine `business-model-context-v3`, saved 23 Dec 2026)?

**Scope.** This was read-only. No code, schema, data, prompt, configuration or weight changed. There were no
migrations, ingestion jobs or Claude API calls. Database reads were SELECTs inside read-only transactions on
production. Source checks used official sites only.

The one file change outside this folder was made on your instruction during the audit: `WebSearch` and `WebFetch`
were added to the allow list in `.claude/settings.json`.

## Documents (this folder)

| # | Document | What it holds |
|---|---|---|
| 1 | [INDUSTRY_FRAMEWORK_INVENTORY.md](INDUSTRY_FRAMEWORK_INVENTORY.md) | all 82 frameworks, 66 ratio labels, data mapping, page inconsistencies |
| 2 | [EXISTING_INDUSTRY_ANALYSIS_AUDIT.md](EXISTING_INDUSTRY_ANALYSIS_AUDIT.md) | the app's frameworks, classification, 7 peer paths, ratio definitions, UI, prompts, 21 defects |
| 3 | [INDUSTRY_RATIO_GAP_ANALYSIS.md](INDUSTRY_RATIO_GAP_ANALYSIS.md) | 13 cross-cutting gaps; 82-framework matrix; 66-ratio matrix |
| 4 | [SOURCE_VERIFICATION_REGISTER.md](SOURCE_VERIFICATION_REGISTER.md) | 47 definition items and 13 threshold groups, classed A–D, with URLs and limitations |
| 5 | [BUSINESS_MODEL_CLASSIFICATION_AUDIT.md](BUSINESS_MODEL_CLASSIFICATION_AUDIT.md) | the examples test, provisional route, peer counts, hierarchy and statuses |
| 6 | [RATIO_CALCULATION_AND_PEER_VALIDATION.md](RATIO_CALCULATION_AND_PEER_VALIDATION.md) | real-data checks (ROCE, OPM, basis, FY), ratio specifications, peer rules |
| 7 | [PROPOSED_INDUSTRY_RATIO_ARCHITECTURE.md](PROPOSED_INDUSTRY_RATIO_ARCHITECTURE.md) | context layer beside the existing frameworks: registries, classification, peer engine |
| 8 | [INDUSTRY_ANALYSIS_UI_UX_BLUEPRINT.md](INDUSTRY_ANALYSIS_UI_UX_BLUEPRINT.md) | Sector-tab card, band view, review state, reference page, review queue |
| 9 | [PHASED_IMPLEMENTATION_ROADMAP.md](PHASED_IMPLEMENTATION_ROADMAP.md) | phases I0–I9, each needing your approval |
| 10 | this summary | — |
| — | [appendix/](appendix/) | `framework_catalogue.json`, `ratio_dictionary.json`, `FINDINGS_REGISTER.md`, `QUERIES.md` |

## Counts

**Reference page**
- Frameworks: **82** = 55 business-model + 25 industry bands + 2 under review.
- Ratio rows across all frameworks: **698** (420 first-level, 278 supporting); distinct labels: **66**.

**Existing app**
- **40** framework classes, the 34 frameworks plus sub-types.
- **147** distinct metric ids and **178** basic-industry map entries.
- **2,624** active stocks, in **188** named NSE basic industries; 10 stocks have none.

**Gap matrix**
- 6 frameworks covered (all of them band frameworks).
- 4 partial with a conflict in evaluation mode.
- 65 partial.
- 5 missing because no Indian industry routes there (the semiconductor models).
- 2 missing because the app has no review status.
- All 55 business-model frameworks conflict with the app's fixed-threshold method.

**Classification**
- 35 of 55 business models have a clean provisional route from NSE's basic industry; 20 do not.
- 38 Indian curated examples were tested. EMS alone spreads across 5 basic industries.

**Sources**
- Definitions: 15 class A, 4 class A with a caveat, 25 class B, 3 class C.
- Thresholds: 12 class B, 1 class D.
- **None of the page's good/fair bands has an official source.**

**Findings register**
- 21 app defects (F-01 to F-21), 10 page issues, 10 classification findings, 6 calculation findings, 13 gaps.
- 15 decisions are needed.

## The most important issues

1. **Banks, NBFCs and insurers show no sector metrics today.** This is a pre-existing defect, F-01. `key_metrics_for`
   compares tags such as `bank` with NSE names such as "Private Sector Bank", so all 52 lender and insurer metrics
   are filtered out of the Sector tab, the peer columns and the bank AI prompt. Separately, in every framework, red
   flags that depend on ledger values never trigger in the Sector tab's flag list (F-02).
2. **Insurer ratios have no data.** Solvency, VNB and persistency have no producer, and the combined ratio is computed only
   in a separate store the insurance framework never reads (F-03), even though
   official definitions exist: IRDAI regulations, the IRDAI master circular of 17 May 2024, and actuarial standard
   APS 10.
3. **Evaluation mode.** The app scores every metric on fixed thresholds. The page uses fixed bands only for 25
   industries and peer context for 55 business models.
   - The sector score is not part of `overall`.
   - The good/fair status chips are shown, and P&L peer percentiles do move `overall`.
4. **Peers are not like for like.**
   - Seven peer paths use different rules.
   - Some fall back to the broad sector (F-04).
   - `peer_stats` mixes consolidated and standalone figures, accepts data up to 730 days old, and mixes TTM with full
     fiscal years (F-05).
   - 167 companies have consolidated data older than their standalone data.
5. **Definitions are mixed.**
   - `ebitda_margin`, used in 34 of the 40 framework classes, is Screener OPM: operating profit ÷ sales, not verified EBITDA.
   - OPM and EBIT margin differ by a median 3 points.
   - The page's "Operating margin = EBITDA ÷ revenue" itself differs from official usage (ICAI, SEBI LODR).
   - Revenue growth is a 3-year CAGR in all 40 framework classes, where the page uses the latest full-year growth.
6. **ROCE.** Screener's ROCE is close to EBIT ÷ *average* (net worth + borrowings): 53% of companies within 0.5
   points. The page's average-capital ROCE needs current liabilities, which the ledger does not hold. Under your rule,
   Reported ROCE from Screener stays the first-level ROCE.
7. **NSE's taxonomy cannot identify several business models** (EMS, defence sub-models, non-life insurance types,
   pharma mix, semiconductors). NSE's own classification rule (a segment above 50% of revenue, otherwise
   Diversified) gives a sourced method for primary-model classification.
8. **Thresholds have no official anchor.** The official numbers are regulatory floors, which are far looser than the
   page's bands:
   - RBI's bank PCA trigger is Net NPA ≥ 6%, against the page's "fair" of ≤ 1.5%;
   - RBI's NBFC PCA trigger is CRAR below 15%;
   - IRDAI's solvency control level is 150%.

## Architecture recommended

Add a **business-model context layer beside** the existing sector frameworks, without replacing them:
- **Ratio registry and framework registry, held as data.**
  - Each ratio has one id, its basis and period, and its source class.
  - The 82 frameworks are seeded from the page.
- **Business-model classification:** CURATED, PROVISIONAL or REVIEW, keyed by ISIN. Evidence comes from BRSR
  Section A, Ind AS 108 segments and NSE's basic industry, and every change is audited.
- **Peer context engine:**
  - peers share the business model, basis and full fiscal year;
  - the n gates are 4 for a median, 10 for quartiles and 20 for P10/P90;
  - a provisional model gives descriptive figures only;
  - context ratios are never ranked;
  - valuation is shown separately.
- **Existing scores, weights, gates and decisions stay unchanged** unless you decide otherwise.

## Phases (each needs your approval)

| Phase | What it does |
|---|---|
| **I0** | Fixes the pre-existing display defects: F-01, F-02, F-10, F-16 |
| **I1** | Ratio registry and calculator |
| **I2** | Framework registry and the reference page |
| **I3** | Classification and the review queue (new tables) |
| **I4** | Peer context engine and the Sector-tab card |
| **I5** | Corrects the peer paths; this changes peers and scores, so it needs a before/after review |
| **I6** | New data: NSE XBRL current liabilities and EBITDA, insurer disclosures, lender and operating KPIs |
| **I7** | Band frameworks shown with their source class |
| **I8** | Optional scoring decisions |
| **I9** | AI and report integration |

## Decisions needed from you

The full list, with recommendations, is in [appendix/FINDINGS_REGISTER.md](appendix/FINDINGS_REGISTER.md).

- **D-RM-1** Approve **I0** first. It fixes what you can't see today for lenders and insurers, and no score changes.
- **D-AR-1** Should business-model context ever feed a score? Recommended: **no**.
- **D-CL-1 to D-CL-4**
  - Use NSE's more-than-50%-of-revenue rule for the primary model.
  - Shown-only secondary model at 20% or more.
  - The first curated batch is the page's 38 Indian examples, keyed by ISIN.
  - Put the split groups into REVIEW.
- **D-PE-1 and D-PE-2** Remove the broad-sector peer fallbacks, and make `peer_stats` per basis and per fiscal year.
- **D-SC-1 to D-SC-4**
  - Take working-capital days, receivable days and CCC out of the scores.
  - Move valuation out of the sector scores.
  - Choose how to handle the 25 bands: keep the app's, adopt the page's, or show both.
  - Treat regulatory floors as flags only.
- **D-RA-1 to D-RA-3**
  - Don't adopt "P/E (normalised)" until a method is defined.
  - EBITDA source and Ind AS 116 basis.
  - Whether to ingest current liabilities.

## Limitations

- Several official PDFs could not be opened:
  - the MCA Schedule III original (403), with ICAI's reproduction used instead;
  - ICAI's Guidance Note (Jan 2022);
  - RBI's Annex III (captcha);
  - the DGCA and CEA definitions.
  The register lists them all.
- I re-fetched one item myself (the RBI PCA thresholds). The rest come from the research agent's reading, and each is
  marked Y (opened) or N (search result).
- Not checked:
  - every non-lender threshold, point by point;
  - 20 of the 22 sector specifications, ratio by ratio;
  - `llm/schemas/ai_analysis.py`;
  - the field lists in the investor-presentation prompts.
- Company examples come from the reference page. They are reference data, not recommendations.
