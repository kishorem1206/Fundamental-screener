# Screener remediation roadmap (TANLA review, 6 Dec 2026)

## Context
The GPT-OSS vs Claude review of TANLA (`GPTOSS_vs_Claude_Analysis_Review.md`) listed report problems in 7 areas.

This roadmap:
- traces each problem to code or data;
- corrects the review where it was wrong;
- proposes the smallest fix, one phase at a time, each with its own approval.

**Nothing has been changed.** This investigation used only reads: code, the production DB through `SELECT`, the cached HTML and the PDF text.

**Status labels used below:**
- **VERIFIED:** seen in code or data.
- **HYPOTHESIS:** likely, not yet proven.
- **UNAVAILABLE:** the data does not exist in the app.

### Executive summary
1. **The PDF is built from a stale frontend bundle (VERIFIED).**
   - The export template was last built on 15 Nov. 24 frontend source files are newer.
   - The backend data is correct: `reports/FA-2026-000141.html` embeds `peer_multiple.peers_used`.
   - The normal UI is not affected, because it runs from source.
   - Two caches keep stale output: the HTML is rebuilt only when missing, and the PDF only when `report_path` is missing.
2. **Peer benchmark.**
   - The P/E median of 63.16 is a plain median of 5 NSE TTM P/Es: Capillary 63.2, Subex 27.9, Nucleus 15.7, Technvision 827.6, Ramco 78.6. Quick Heal is loss-making and has no P/E.
   - **Peer medians and percentiles feed no score and no `valuation_view`.** Both use fixed thresholds (`scoring.py:809-819`, `:269`). They are display, plus (missing) AI context.
   - With n = 5, an IQR fence keeps or drops Technvision depending on the quantile method. It is not a robust rule here.
3. **TANLA's template.** NSE basic industry is "Software Products", which maps to the IT-services template, as do all 17 Software Products stocks.
   - Its EBIT margin is 13.67% (Screener). That triggers the MEDIUM "Below-Par EBIT Margin" flag, a services norm.
   - The billed-headcount driver text comes from `fundamental/bie/sector.py:73`.
   - Flags feed no score and no decision gate. They do reach the risk list and the PDF.
4. **AI inputs.**
   - The AI context has no peer data, even though `peers` is passed to `_run_ai_analysis` and never used.
   - It has no cash-flow series, no latest-quarter YoY, no news and no technicals.
   - The CFO series (−10.6% FY26) is already in `metrics` at that stage.
   - Latest-quarter YoY is computed only later, at stage 95.
   - Customer concentration: **UNAVAILABLE**.
   - Karix Supreme Court news: in `company_news` (26 Nov). Not in the AI context, not in the risk flags.
5. **AI interpretation.**
   - GPT-OSS errors A1–A3 were fixed in code on 6 Dec: `basic_industry` instruction, `NET_CASH`, `check_conviction`. **No GPT-OSS run since**, so they are unverified on that path.
   - Claude's "modest" EBITDA margin at the 86th percentile: the model was never given the percentile.
   - "Margin of safety": the model was given no valuation range.
6. **"Near breakout."** The label is set by a breakout event in the last 8 weeks (13 Nov), not by price proximity. TANLA is 12.9% below its 52-week high, and the proximity threshold is 10%.
   - The +14.7% figure is a different measure: the distance to the *daily trendline*.
   - "MACD bearish" is daily. Weekly MACD (31.9 > 20.5) is bullish.
   - The label conflates two concepts. No formula is wrong.
7. **Smaller issues.**
   - **The review was wrong on the source of interest coverage.** 91.57× is Screener, not Yahoo: (PBT 634 + interest 7) ÷ 7. With the filing's ₹4.39 Cr finance cost it would be ≈145× (`metric_validations` already holds 145.46). This is a definition and source difference.
   - The price date is `date.today()` at retrieval (`fundamental/bie/pipeline.py:116`), not the trade date. Hence Saturday 2026-12-05.
   - Extra finding: the watch list gives the 7 Apr "Regulatory Order" acquisition wording ("completion, cost and first reported contribution").

### Corrections to the review
| Item | Review said | Verified |
|---|---|---|
| D6/A10 | Interest coverage 91.57× "from Yahoo" | Screener (`_metric_sources.interest_coverage = SCREENER`, `pnl_engine.py:214`). Filing-based ≈145×, not 138× (EBIT ÷ interest would give a different figure again) |
| D15 | "near breakout" with the line +14.7% away | The flag comes from a recent breakout event (`technical/stages/runner.py:68-69`). +14.7% is the daily trendline, a separate screen |
| D8 | Contradiction | Correct, but display-only: no effect on scores or gates (`fundamental/framework/decision.py:60-85` uses no sector flags) |

---

## Baseline rule (before every phase)
Copy into `backend/reports/baseline/remediation/<phase>/` (gitignored):
- the root PDFs;
- `backend/reports/FA-2026-000141.{html,pdf}` and `FA-2026-000140.{html,pdf}`;
- the export template (Phase 1);
- `pdftotext` output of the current PDF;
- `uv run pytest tests -q` output, run without bench_env;
- for frontend phases, `npx tsc --noEmit` output.

Verification renders go to a scratch `REPORTS_DIR`, so `reports/` and `fa_analyses.report_path` are untouched. Each phase report lists the files changed, the test results (failures included), and confirms that the other phases were untouched.

---

## Phase 1: PDF export staleness
| | |
|---|---|
| Objective | The PDF shows what the live UI shows: the peer list on the valuation card, the payable-days source label, the net-debt definition labels |
| Root cause (VERIFIED) | 1. `export_dashboard_template.html` (15 Nov) predates the 6 Dec frontend changes. It is rebuilt only by hand: `npm run build:export`, `package.json`; documented in `HOW_TO_RUN.md:182`.<br>2. `editorial_pdf_service.py:50-51` reuses `reports/<id>.html` if it exists.<br>3. `routes/analysis/fundamental.py:219` returns `already_generated` if `report_path` exists |
| Evidence | Data path: `routes/analysis/bie.py:250-268` research_context → `html_export_service.build_export_bundle` → injected JSON (present in the cached HTML) → `EditorialReport.tsx` in the template (old code) |
| Changes | 1. Rebuild the template (`npm run build:export`).<br>2. `editorial_pdf_service.generate_editorial_pdf` and `fundamental.download_report` (html): regenerate the cached HTML when the template is newer than it.<br>3. `generate_report`: return `already_generated` only if the PDF is newer than both the template and the HTML.<br>4. A test that fails when the template is older than the newest file in `frontend/src` (skips if `frontend/` is absent) |
| Files | `backend/app/reporting/editorial_pdf_service.py`, `backend/app/routes/analysis/fundamental.py`, the template (rebuilt), new `backend/tests/reporting/test_export_template_freshness.py` |
| Do not touch | Frontend source, research_context, valuation and peer code, the DB |
| Tests | Unit: cache decisions with temp files (template newer / older than the HTML and the PDF). Integration: render FA-2026-000141 into a scratch `REPORTS_DIR`; `pdftotext`; assert that the peer names from `research_context.peer_multiple.peers_used`, the payable-days source label and the net-debt labels appear, matching the backend values |
| Acceptance | The PDF text contains exactly the backend's peer list and labels. Full suite: no new failures. `tsc` clean. Live UI unchanged |
| Risks | The new bundle also brings every other frontend change since 15 Nov into the PDF: review the PDF page by page against the baseline text diff.<br>On a research_context cache miss, `value_company` writes bie_facts (production). This already happens on any Download click; see Q1 |
| Rollback | Restore the baselined template and the two `.py` files; delete the scratch renders |
| Dependencies | None |

## Phase 2: Peer benchmark quality (display and AI context only)
**Effect on actual data (TANLA, NSE TTM P/E):**

| Method | P/E | Note |
|---|---|---|
| Current plain median, n = 5 | 63.16 | Includes Technvision 827.6 |
| Median, Tukey fence with inclusive quartiles (linear or log) | 45.52 | Drops Technvision; with exclusive quartiles it is kept → **not robust at n = 5** |
| **Aggregate P/E** = Σ market cap ÷ Σ earnings (earnings = mcap ÷ P/E) | **47.6** | No exclusion; a tiny-earnings peer adds its full market cap but almost no earnings, so it can't dominate the way it does a median of ratios; the standard index-P/E construction |
| BIE peer lens (deep valuation; its own P/E = market cap ÷ full-year PAT; ≤60× and positive earnings) | 40.0 | Subex 40.0, Nucleus 13.6, Ramco 54.0; Capillary left out (76.8×), Quick Heal (loss), Technvision (no full-year statements). *Corrected 6 Dec during Phase 1: the earlier "21.79 from 2 peers" applied the ≤60× rule to the NSE TTM P/Es, which this lens does not use* |

| | |
|---|---|
| Objective | A defensible, labelled P/E benchmark, without arbitrary removal or a universal cap |
| Proposal | Keep the median and the rank percentile for every metric. **For P/E only**, add an aggregate P/E with: n used; loss-makers shown as "n.m." and counted; the range. The text says which figure is the headline (Q2) |
| Root cause (VERIFIED) | `orchestrator._find_peers` (≈2032-2210): `statistics.median` of ratios with a small n |
| Files | `backend/app/fundamental/pipeline/orchestrator.py` (`_find_peers` only); `frontend/src/pages/full-analysis/tabs/PeerSection.tsx` and `EditorialReport.tsx` (the label); `types.ts` |
| Do not touch | `scoring.py`, the framework scores, `fundamental/bie/valuation.py` (its separate ≤60× rule is Q3), peer selection (Q4) |
| Tests | Unit: aggregate P/E on the TANLA numbers above = 47.6; loss-makers excluded from the denominator and counted; n = 0 and 1 handled. Regression: the medians and percentiles of every other metric unchanged; the scores of 3 stocks unchanged |
| Acceptance | TANLA shows 47.6 aggregate, n = 5 with 1 n.m. Scores identical |
| Risks | The UI shows two P/E benchmarks (median and aggregate), which could confuse; mitigated by labels |
| Rollback | Revert the 3–4 files. No stored data is changed (peers JSON is written per new analysis only) |
| Dependencies | Phase 1 (the PDF shows new frontend fields only after a rebuild) |

## Phase 3: Business-model fit for "Software Products"
| | |
|---|---|
| Objective | No IT-services-only flags or drivers for a software-products business. Scoring weights unchanged |
| Root cause (VERIFIED) | `classification_map.py:214` maps 'software products' to Information Technology → `ITServicesSector`. Rules `it_services.py:230-280` are written for services. `fundamental/bie/sector.py:73` driver text. Existing templates checked: telecom (operator ARPU), fintech, services and generic; **none fits CPaaS or software products** |
| Changes | 1. `ITServicesSector._check_rule`: skip the services-only flags for basic industry "Software Products". The rules affected are the EBIT 12–16 "Below-Par", attrition, and utilisation/headcount items (Q5: confirm the list). Implemented by passing `basic_industry` through `financial_data` (already available in `company_info`).<br>2. `fundamental/bie/sector.py` `DRIVERS`: add a "Software Products" key (precedent: Life/General Insurance are keyed by basic industry). Proposed text: "Revenue = customers × usage or licences × price per unit; recurring share and net retention" (wording: Q5) |
| Files | `backend/app/fundamental/sectors/it_services.py`, `backend/app/fundamental/bie/sector.py`, tests |
| Do not touch | `SECTOR_WEIGHTS`, metric thresholds, `compute_sector_score`, the registry |
| Tests | TANLA metrics (EBIT 13.67): no "Below-Par" flag; Infosys-like basic industry "Computers - Software & Consulting": the flag still fires at 14%. Sector score identical before and after for 3 stocks. Driver text by basic industry |
| Acceptance | The TANLA risk list loses only the services flags; scores identical; IT-services stocks unchanged |
| Risks | The other 16 Software Products stocks also lose these flags (intended, listed in the phase report) |
| Rollback | Revert the 2 files |
| Dependencies | None (independent of 1 and 2) |

## Phase 4: AI input completeness (no invented data)
| Item | Availability at AI stage (90) | Proposed input |
|---|---|---|
| CFO −10.6% vs operating profit +11% | **VERIFIED available**: `metrics.cfo_series`, `cfo_to_pat_series`; operating profit from `ebitda_series` | Add `cash_flow: {cfo_yoy_pct, operating_profit_yoy_pct, cfo_to_pat latest and prior}`, computed in code |
| Q sales +25% YoY | Raw quarterly rows ingested (stage ~1045); latest-quarter YoY computed only at stage 95 | Compute the latest-quarter YoY from the ledger quarter series (`quarter_series`, already used by `quarterly_growth.py`). Label the period |
| ValueFirst contribution | NSE announcement 28 Jul 2026 exists; the inorganic contribution is **UNAVAILABLE** | Pass the event (date, title) only; instruct the model not to estimate the contribution |
| Customer concentration | **UNAVAILABLE** (no ledger row; `qtr_it_top10_client_pct` empty) | Nothing; listed in `unavailable_metrics` |
| Karix Supreme Court ruling | `company_news` 26 Nov (headline and summary) | Add `recent_material_news`: last 90 days, max 5 headlines with date and source, from stored rows only |
| Peer position | `peers` passed but unused (VERIFIED) | Add `peer_position: {metric: {value, median, percentile, n}}` for the key metrics |

| | |
|---|---|
| Files | `backend/app/fundamental/pipeline/orchestrator.py` (`_run_ai_analysis` context and closing rules only); `backend/app/llm/schemas` unchanged |
| Do not touch | Stage order, scoring, ingestion |
| Tests | Unit: the context builder on stored FA-2026-000141 inputs contains these fields with the exact values (CFO −10.6%, EBITDA margin percentile 86, the Karix headline). Missing data → the key is absent, not null-filled |
| Acceptance | Context values match the DB. One live Opus run on TANLA **only with your approval**: est. ~8K input / ~3K output tokens, about $0.10 |
| Risks | A larger prompt (tokens and cost). The model could over-weight news headlines |
| Rollback | Revert `_run_ai_analysis` |
| Dependencies | Phase 2 (sensible peer benchmark), Phase 3 (correct flags) |

## Phase 5: AI interpretation validation (deterministic, no second LLM)
| | |
|---|---|
| Root causes | A1–A3 (GPT-OSS): fixed in code 6 Dec (`orchestrator.py` closing rules; `ai_schema.check_conviction:179`), unverified on groq. A4 (growth contradiction): no check (HYPOTHESIS: needs the volatility label in context). A11 ("modest" at the 86th percentile): input gap (Phase 4) plus no relative-claim check. A12 ("margin of safety"): no valuation range in context |
| Changes | In `backend/app/llm/ai_schema.py`, following the `check_directions` pattern (drop the contradicting sentence, record it):<br>1. `check_peer_claims`: weak-relative words ("modest", "below peers", "weak", "lags") about a metric whose percentile ≥ 75, or strong words at ≤ 25 → drop the sentence.<br>2. `check_unsupported_valuation`: "margin of safety", "undervalued", "upside" when the context has no valuation range → drop the sentence.<br>Wire both after `check_directions` in `_run_ai_analysis` |
| Do not touch | The scoring model, the AI schema fields, the prompt beyond one closing-rule line per check |
| Tests | Unit cases from the TANLA texts (A11 and A12 removed; neutral sentences kept); no false drops on 10 stored analyses' AI text (offline, no calls) |
| Acceptance | Zero false drops on the stored set; A11 and A12 removed. GPT-OSS path: one groq run on TANLA to confirm A1–A3 (**your approval**; Groq free tier) |
| Rollback | Remove the 2 calls |
| Dependencies | Phase 4 |

## Phase 6: Technical label consistency (no formula changes)
| | |
|---|---|
| Root cause (VERIFIED) | `research_more.py:386` prints "near breakout" when `near_breakout` is true. `technical/stages/runner.py:68-69` sets it from either proximity (within 10% of the 52-week high) **or** a breakout in the last 8 weeks. TANLA: the 13 Nov breakout; −12.9% from the high |
| Change | `research_more.py:386`: "recent breakout (13 Nov)" when `detail.last_breakout` exists, otherwise "near 52-week high (−x%)". Show the MACD timeframe ("daily MACD bearish") where printed. The technical context to the LLM stays out (no change) |
| Files | `backend/app/reporting/research_more.py` (+ the frontend label if printed there) |
| Do not touch | `app/technical/stages/*` formulas, settings, `stage_scores` |
| Tests | Unit: both branches; TANLA → "recent breakout (2026-11-13)" |
| Rollback | Revert 1 file. Dependencies: none |

## Phase 7: Smaller issues
| Item | Root cause (VERIFIED) | Minimal change | Files |
|---|---|---|---|
| Interest coverage 91.57× vs filing ≈145× | Screener interest ₹7 Cr vs XBRL finance cost ₹4.39 Cr; the user rule "Screener for statements" | **No value change by default (Q6).** Label the definition "(PBT + interest) ÷ interest, Screener" in the report | the report label only |
| Price date Saturday | `fundamental/bie/pipeline.py:116` `today = date.today()` used as `period_end` | Date the price to the latest NSE session on or before retrieval (`markets/daily/session.py:66 sessions()`; or the quote's own timestamp if the archived JSON has one, which is checked first) | `backend/app/fundamental/bie/pipeline.py`, test |
| Regulatory order watch text | The watch list uses acquisition wording for every disclosed event | Event-type-specific wording | located in the Phase 7 investigation (not yet traced) |

Tests: the price date on a Saturday/holiday maps to Friday's session; the label test. Rollback: revert. Dependencies: none.

---

## Order and gates
1 → 2 → 3 → 4 → 5; 6 and 7 are independent (any time after 1). One approval per phase. Live calls (Phases 4 and 5) are asked separately, with tokens and cost.

## Unresolved questions (for you, at the relevant phase)
- **Q1 (Phase 1):** the verification render may trigger research_context's `value_company` write to bie_facts (production) if the 6 h cache has expired. Accept (same as a Download click), or render only from the cached bundle?
- **Q2 (Phase 2):** headline P/E benchmark: aggregate (recommended), or median with aggregate shown second?
- **Q3:** align the BIE peer lens (market cap ÷ full-year PAT, ≤60×: 3 of 6 peers used for TANLA) with the same method? It changes the deep-report fair value; separate phase if yes.
- **Q4:** Route Mobile (highest business similarity, 0.232) is excluded by your "basic industry first" rule. Keep the rule, or allow a high-similarity cross-industry peer?
- **Q5 (Phase 3):** which IT flags to suppress for Software Products, and the driver wording. CPaaS-specific thresholds would need a new template (not proposed).
- **Q6 (Phase 7):** interest-coverage source: keep Screener (current rule) with a label, or prefer the NSE XBRL finance cost (NSE-first rule)? These two rules conflict here.

## Verification (each phase)
- Baseline copies.
- `cd backend && uv run pytest tests -q` (no bench_env).
- `npx tsc --noEmit -p .` for frontend phases.
- Scratch-dir PDF render plus a `pdftotext` diff against the baseline.
- A report to you, then stop.
