# MASTER PROMPT — FINANCIAL RESEARCH ACCURACY & DEEP-ANALYSIS REPORT OVERHAUL

**Target:** Claude Code  
**Project:** Existing Fundamental Screener and company Deep Analysis Report  
**Execution:** Autonomous, sequential, multi-phase implementation  
**Approval:** The user has approved going from phase to phase without asking (26 Dec 2026). Analyse a phase, fix it, then start the next. Still ask before: a commit or push, any change to production data (re-running saved reports included), and any paid Claude call.  
**Log:** `docs/audits/report-accuracy/PHASE_LOG.md`  
**Primary objective:** Make every financial metric, formula, score, benchmark, risk classification, management-statement extraction, AI conclusion, chart, table, and PDF section accurate, traceable, reproducible, and honest about uncertainty.

---

# 0. DECISIONS BY THE USER (26 Dec 2026). THESE COME BEFORE EVERYTHING BELOW

1. **P/E, ROCE, ROE and promoter holding are the figures Screener prints.** Never recalculate them. Where Screener has none, the report says so.
2. **Screener first for every statement figure**, and only the consolidated one, read through `backend/app/fundamental/consolidated.py`. NSE stays the source for prices, market cap and filings.
3. **No "Investment Attractiveness" score** and no other new headline score. No views on whether to buy or sell a stock.
4. **The score must explain itself.** A separate section shows each of the six parts, the smaller parts inside it, the score and share of each, and how they add up to the total.
5. **Working capital days and the cash conversion cycle are both shown**, each under its own name with what it counts, the reason they differ, and the correct number for each.
6. **Averages, trends, days, net debt, AI wording and management statements** (the six faults listed in the phase log) are all to be fixed, for every company and not only the example.
7. **Do not repeat finished work.** `docs/audits/full-analysis-validation/` (36 industries, 23-24 Dec 2026) and commit `07d3ff4` already cover much of phases 1 to 24. Check, note it in the log, move on.
8. **No subagents, no LangGraph, no new documents beyond the one log**, unless the user asks. `CLAUDE.md` stays in force.

---

# 1. MISSION AND DEFINITION OF DONE

You are responsible for auditing and improving the existing application end to end. This is not a UI redesign exercise and not a request to add as many metrics as possible. It is a correctness, reliability, evidence, and analytical-quality programme.

The report must become:

1. **Mathematically correct:** every calculated metric uses a documented, appropriate formula.
2. **Source-correct:** every reported value has traceable provenance.
3. **Period-correct:** quarterly, annual, TTM, point-in-time and as-of-date values are never mixed silently.
4. **Unit-correct:** rupees, lakhs, crores, percentages, shares, days and per-share values are handled consistently.
5. **Basis-correct:** consolidated and standalone figures are not mixed without an explicit label and reason.
6. **Scoring-correct:** weights, thresholds, missing-data treatment and score semantics are explicit and tested.
7. **AI-correct:** the model explains validated evidence; it does not invent facts, calculate authoritative metrics, or override deterministic results.
8. **Internally consistent:** the same metric does not contradict itself across report pages.
9. **Auditable:** a reviewer can trace every important displayed number and factual AI claim to source evidence.
10. **Tested:** known issues become regression tests; normal and adversarial cases are covered.
11. **Conservative:** when the evidence is insufficient, the application says so instead of guessing.

Do not claim that anything is “perfect”. Demonstrate correctness with source lineage, reproducible calculations, tests and independent review. A clearly disclosed unknown is better than a fabricated answer.

I authorise you to work through the phases without asking me for routine approval after each one. Finish each phase, record evidence, and move to the next. If an operation would be destructive, irreversible, production-affecting, or externally consequential, do not perform it. Complete all safe work around that blocker and continue with independent phases.

---

# 2. CONTEXT: FINDINGS FROM THE REVIEWED REPORT

The reviewed example was a Lohia Corporation (NSE: LCL) deep-analysis PDF dated 25 December 2026. The following are investigation leads, not unquestionable facts. Reproduce them from actual code, source records and report output before fixing anything.

## 2.1 Working-capital inconsistency

One section showed Working Capital Days = 3 days. Another showed:

- Receivable days = 29
- Inventory days = 150
- Payable days = 53
- Cash Conversion Cycle = 126 days

The conventional calculation is:

`CCC = Receivable Days + Inventory Days - Payable Days`

`29 + 150 - 53 = 126 days`

The three-day figure may be a different metric or a defect. Trace its exact definition and inputs. If it is a different metric, rename it and distinguish it with a tooltip and formula. If wrong, fix the canonical calculation and every consumer. Add a regression fixture using these exact inputs.

## 2.2 ROCE decline despite margin expansion

The report showed:

- FY25 ROCE: 59%
- FY26 ROCE: 48%
- FY25 EBITDA margin: 16.1%
- FY26 EBITDA margin: 18.7%

Investigate the decline in capital efficiency while margins improved. Do not recompute ROCE: use the figure Screener prints for the group, and check only its basis and period. (Found: 59% and 48% were the parent's own figures. The group's is 44% for FY26, the only year on file, so there is no decline to explain.) Do not invent a causal explanation if the available inputs do not prove it.

## 2.3 P&L component score concentration

A P&L score of 92.5/100 was displayed with:

- Sector margin: weight 25%, score 70
- Margin headroom: weight 20%, score 100
- Doubling velocity: weight 20%, score 100
- Earnings quality: weight 20%, score 100
- Structural ratio: weight 15%, score 100

Recompute the arithmetic and inspect the rules. Why did four components receive perfect scores? Check missing-input defaults, sample size, thresholds, caps, peer data and history requirements. Missing evidence must never silently produce 100/100.

## 2.4 FCF discrepancy

The report showed:

- Computed CFO: ₹325 Cr
- Reported FCF: ₹294 Cr
- CFO minus capex: ₹292 Cr

Investigate the ₹2 Cr difference. Check rounding, capex definition, signs, units, period, basis, CWIP, PPE, intangibles and exceptional classifications. Keep provider-reported FCF separate from application-calculated FCF. Do not force the figures to match. Explain the difference or raise a validation warning.

## 2.5 Balance sheet and working capital

The report showed:

- Debt/equity: 0.20x
- Net debt: ₹106 Cr
- Net debt/EBITDA: 0.33x
- Current ratio: 1.28x
- Inventory days: 150
- CCC: 126 days
- Balance-sheet coverage around 52%

Distinguish metrics that are:
- Not disclosed by the company.
- Not supplied by the provider.
- Not ingested by this application.
- Not computable from available statements.
- Not applicable.
- Stale.
- Failed to parse.
- Failed to map.

Do not collapse these into one generic “unavailable” state.

## 2.6 Overall score semantics

The report showed approximately:

- Growth: 98.1, weight 24%
- Profitability: 90.0, weight 23%
- Cash flow: 92.4, weight 17%
- Balance sheet: 77.9, weight 19%
- Efficiency: 58.6, weight 12%
- Valuation: 62.9, weight 5%
- Overall: 84.9

Recompute from actual unrounded component values and configured weights. Verify the total, weight sum, normalisation and missing-data policy. A low valuation weight may be suitable for a Business Quality Score but not necessarily for an Investment Attractiveness Score. Determine what the score actually measures and show it in its own section: the six parts, the smaller parts inside each with their own scores and shares, and the sum. No Investment Attractiveness score. Do not change weights.

## 2.7 Peer comparison and valuation

The report compared P/E around 22.2x with a peer aggregate around 99.6x, using a small peer sample. Inspect peer selection, business-model comparability, positive/negative earnings, mean versus median versus aggregate, outliers, date alignment, financial basis, stale values and sample size. A lower multiple does not automatically establish undervaluation.

## 2.8 Business model, value chain and governance

The report had incomplete value-chain fields such as “Buys: Not disclosed” and empty “Makes and operates” / “Sells to” fields. It also listed director changes/resignations around 4–5 November 2026.

Do not invent suppliers, customers, products or reasons for resignations. Render unavailable fields with explicit reason codes. A director resignation is not automatically a red flag. Verify the official reason, date, role, board-composition impact and source.

## 2.9 Technical data inconsistency

The report showed approximately:
- Price ₹470
- 50-day average ₹504
- RSI 43.9
- MACD labelled bullish
- Volume versus average 26%
- One-month return +1.2% versus Nifty -0.3%
- Three-month return -18.4% versus Nifty +9.6%
- Daily/weekly/monthly trend = “No data” while other indicators existed
- One-year return unavailable despite a one-year chart

Trace timeframe, candles, data timestamps, corporate-action adjustments, trading calendar and indicator warm-up requirements. Different indicators may legitimately have different availability, but explain why. Do not substitute zero or infer a trend from insufficient history. Define exactly what “MACD bullish” means; MACD above its signal line is not the same as MACD above zero.

## 2.10 Management statement classification

The report appeared to risk confusing:
- ₹30–35 Cr spare-parts business with total company revenue guidance.
- Capacity capable of supporting ₹2,500 Cr revenue with a revenue forecast.
- ₹13,000 Cr inquiry pipeline with confirmed order book.
- 19–21% EBITDA internal target with formal guidance.
- ₹1,200–1,300 Cr H2 estimate with a full-year forecast.

These are different meanings. Preserve the exact quotation and classify each statement. Required types include:

`HISTORICAL_FACT`, `FORMAL_GUIDANCE`, `INTERNAL_TARGET`, `CAPACITY_POTENTIAL`, `INQUIRY_PIPELINE`, `ORDER_BOOK`, `MANAGEMENT_EXPECTATION`, `CONDITIONAL_OUTLOOK`, `GENERAL_COMMENTARY`, `NOT_CLASSIFIABLE`.

A usable guidance record needs metric, value, unit, period, business context, statement type, conditionality, exact quotation and source locator.

## 2.11 AI commentary concerns

The report appeared to infer:
- “Strong moat” from high margins and revenue CAGR.
- “Sustainable growth trajectory” from limited quarterly history.
- Undervaluation from lower peer multiples.
- CFO growth without clearly visible comparative values.

High margins and growth alone do not prove a moat. A single quarter does not prove sustainability. A lower peer multiple does not prove undervaluation. Numerical claims must map to validated facts.

## 2.12 Data quality and confidence

The report showed overall data quality around 83.3%, confidence around 66%, and engine-specific coverage. Trace each formula. Keep separate:
- Completeness.
- Source quality.
- Freshness.
- Consistency.
- History depth.
- Analytical confidence.

Do not use an LLM’s self-reported confidence as a substitute for evidence quality.

---

# 3. NON-NEGOTIABLE SAFETY AND REPOSITORY RULES

## 3.1 Inspect first

Before editing:
1. Find repository root.
2. Read all applicable `CLAUDE.md`, README, architecture, developer, testing and contribution instructions.
3. Inspect Git branch, status, staged changes, modified files, untracked files and recent commits.
4. Inspect package manifests, project scripts, environment examples and test configuration.
5. Map backend, frontend, database, workers, schedulers, LLM, analytics, API and PDF/report code.
6. Identify report generation entry points and all upstream dependencies.
7. Identify running services and ports without stopping them.
8. Identify database configuration without printing secret values.
9. Establish baseline test results.
10. Record a report pipeline map.

Do not assume filenames, symbols, commands, routes, schemas, database tables, MCP tools or skills. Discover them.

## 3.2 Preserve existing user work

Treat all existing modifications and untracked files as user-owned unless proven otherwise.

Never run:
- `git reset --hard`
- `git clean -fd` or similar destructive cleanup
- broad checkout/revert operations
- force pushes
- destructive database commands
- production migrations
- commands that overwrite user files without inspecting them

Do not overwrite `.env`, secrets, credentials, database URLs, production URLs, service ports or unrelated work. Do not delete files merely because they appear unused. Do not reformat the whole repository. Do not alter live financial records or broker data. Do not perform live trades, orders, payments, emails or external account actions.

Use local/disposable test data. Prefer additive, backward-compatible changes. If a necessary operation is unsafe, document it and continue safe work.

## 3.3 Autonomous execution

Do not ask me to approve routine phases. Before each phase, internally establish objective, scope, dependencies, risks, acceptance criteria, tests and rollback plan. Implement, test, document, then continue.

If blocked, mark the blocker and continue with independent safe phases. Never claim success without evidence.

## 3.4 No fake correctness

Never:
- Claim tests passed unless actually run.
- Change expected test values just to match defective code.
- Replace missing values with zero.
- Give missing evidence a perfect score.
- Treat null, zero, N/A, not disclosed, stale and not computable as equivalent.
- Allow the LLM to invent data or override deterministic metrics.
- Treat successful PDF rendering as proof of financial correctness.
- Suppress warnings to make a report look clean.

---

# 4. REQUIRED CLAUDE CODE CAPABILITIES: SKILLS, SUBAGENTS, HOOKS, TOOLS, LANGGRAPH

Discover the actual capabilities available in this installation. Never hallucinate tool or skill names.

## 4.1 Skills — MUST USE WHEN RELEVANT

At the beginning:
- Discover installed skills and descriptions.
- Read the full instructions for every relevant skill before invoking its workflow.
- Use repository exploration, debugging, testing, data analysis, PDF/report inspection, architecture or other relevant skills if available.
- Follow skill prerequisites.
- Record which skills were used and for what.
- If no relevant skill exists, proceed with standard tools and record that.

Do not claim to have used a skill unless you actually read/invoked it.

## 4.2 Subagents — NOT USED (user's standing rule: only when asked)

The roles below are a checklist for the reviewer, not agents to start. Were they ever asked for: use read-only subagents in parallel for independent work. Suggested roles:

1. **Financial Formula Auditor:** derive formula definitions, periods, units, edge cases and expected outputs.
2. **Data Lineage Auditor:** trace provider → ingestion → mapping → database → calculation → report.
3. **Scoring Auditor:** weights, thresholds, score semantics, peer benchmarks, missing data and perfect-score risks.
4. **AI/Prompt Auditor:** prompts, structured output, evidence binding, statement classification and unsupported claims.
5. **PDF/UI Auditor:** every page, section, label, chart, table, empty state and footnote.
6. **Test Engineer:** existing coverage, missing regression fixtures, property tests and integration strategy.
7. **Security/Reliability Auditor:** secrets, external calls, prompt injection, retries, logging and unsafe operations.

Give every agent a bounded task, expected deliverable and instruction to cite exact files, symbols, formulas and line references. Do not let read-only auditors edit files. Parallelise independent retrieval only. Do not allow multiple agents to edit the same files concurrently. Treat agent findings as hypotheses until verified.

After implementation, use fresh independent reviewers to challenge the changes and actively search for counterexamples.

## 4.3 Hooks — INSPECT FIRST, ADD ONLY IF USEFUL

Inspect existing hooks and preserve them. If supported by the installed Claude Code version, consider narrowly scoped hooks for:
- Protecting `.env`, secrets and database configuration.
- Preventing destructive Git/database commands.
- Running targeted tests or lint on changed files.
- Requiring phase-log updates.
- Detecting accidental edits outside scope.

Hooks must not recursively trigger themselves, silently rewrite files, or create an infinite loop. Test and document every new hook, including failure behaviour and disable procedure. Do not add hooks merely for the sake of adding hooks.

## 4.4 Tools and MCP

Discover available tools and MCP integrations. Use only tools that materially help. Prefer local source, local fixtures, existing tests and reproducible data. Use official sources for accounting definitions, filings, exchange disclosures and provider API documentation when external verification is necessary. Record source URL, publication date, access date and locator. Do not expose secrets or private application data to external services. Do not rely on search snippets as authoritative evidence.

## 4.5 LangGraph — CONDITIONAL, NOT AUTOMATIC

Inspect the current orchestration before deciding. Use LangGraph only if there is a real requirement for stateful multi-step workflows, branching, retries, checkpoints, recoverability and review that the existing architecture cannot safely provide.

A potentially justified workflow is:
1. Assemble validated evidence.
2. Classify claims/statements.
3. Draft structured interpretation.
4. Validate claims against evidence.
5. Reject or repair unsupported claims.
6. Produce final structured commentary.
7. Persist provenance and validation results.

If a simpler deterministic service plus structured model call meets the requirement, do not add LangGraph. If justified, adopt it incrementally and preserve a fallback where practical. Do not migrate the whole application just to use a framework.

## 4.6 Plan Mode

Use Plan Mode for the initial audit and major architectural changes. The user has authorised autonomous execution: do not stop and wait for routine plan approval. Use the plan as an execution checkpoint, then implement safe work.

---

# 5. DOCUMENTATION DELIVERABLES

One document only: `docs/audits/report-accuracy/PHASE_LOG.md`. The topics below are headings to cover in it where there is something new to say, not separate files:

- `00_EXECUTIVE_AUDIT.md` — architecture, report pipeline, findings, severity, baseline.
- `01_DATA_LINEAGE.md` — source → ingestion → field → formula → report location.
- `02_FORMULA_CATALOG.md` — canonical formulas, units, periods, edge cases, versions.
- `03_SCORING_METHODOLOGY.md` — components, weights, thresholds, missing-data policy and examples.
- `04_AI_EVIDENCE_CONTRACT.md` — evidence schema, claim rules, forbidden inference, statement taxonomy.
- `05_VALIDATION_RULES.md` — metric, cross-metric, cross-section and report checks.
- `06_TEST_STRATEGY.md` — unit, property, integration, contract, regression and end-to-end tests.
- `07_PHASE_LOG.md` — phase status, files, commands, test outcomes, blockers and next step.
- `08_KNOWN_LIMITATIONS.md` — unresolved data gaps, ambiguities and unsupported calculations.
- `09_FINAL_ACCEPTANCE_REPORT.md` — final verification, remaining risks and evidence.

Do not create redundant documents if equivalent maintained documents already exist.

---

# 6. PHASE-BY-PHASE EXECUTION PLAN

Do not merge phases merely to finish faster. Split a phase further if the change is too broad. Each phase must use the execution loop in Section 8.

## PHASE 0 — Baseline and safety
- Inspect instructions, Git state, runtime, environment variable names, test commands and report pipeline.
- Identify all user changes and protect them.
- Do not alter database state or stop services.
- Record baseline tests and existing failures.
- Create audit and phase-log documents.

**Exit:** repository state and report architecture are understood; no user work lost.

## PHASE 1 — Report inventory
Inventory every metric, score, chart, table, label, risk, AI claim and conditional section across all report templates. Record page, section, internal key, source, formula, unit, period, basis, rounding, missing-data behaviour and code owner.

**Exit:** every displayed metric has a definition/owner or is explicitly unresolved.

## PHASE 2 — Data lineage
Trace every important value from provider/source through ingestion, parsing, normalisation, storage, calculation, API, frontend/PDF and AI evidence. Preserve raw reported values separately from calculated values.

**Exit:** material values can be traced to source inputs and transformations.

## PHASE 3 — Period, unit and basis normalisation
Audit FY, quarter, TTM, YTD, as-of-date and point-in-time semantics. Audit rupees/lakhs/crores, percent/decimal, shares, per-share values, days, currency and sign conventions. Audit consolidated/standalone basis and annualisation.

**Exit:** mismatched units, periods and bases are detected before calculation.

## PHASE 4 — Canonical formula catalogue
Create one canonical implementation per metric. Remove duplicate calculations from PDF/frontend/prompt code where safe. Document definitions, inputs, denominator, units, period, rounding and edge cases.

Audit at least:
- Revenue, EBITDA, EBIT, PAT, margins, EPS, growth, CAGR, operating leverage.
- Debt, cash, net debt, debt/equity, net debt/EBITDA, current/quick ratio, interest coverage.
- Receivable, inventory and payable days; working capital; CCC.
- CFO, CFI, CFF, capex, FCF, CFO/PAT, FCF/PAT, cumulative cash conversion.
- ROE and ROCE: Screener's printed figures, never recalculated. ROA, ROIC if supported, asset turnover and capital employed.
- P/E: Screener's printed figure, never recalculated. P/B, EV, EV/EBITDA, EV/Sales, earnings yield, FCF yield and share count.
- Price return, total return if supported, relative return, CAGR and drawdown if supported.

Do not blindly impose textbook formulas if the company/provider definitions differ. Document the chosen convention and proxy inputs.

**Exit:** each material metric has a canonical, tested formula or a documented source definition.

## PHASE 5 — Working-capital reconciliation
Screener's receivable, inventory and payable days, cash conversion cycle and working capital days are the figures shown (decision 5).
Trace the three-day value and 126-day CCC. Check label collision, aliasing, average versus closing balances, days-per-year convention, denominator, units and period. Use fixture `29 + 150 - 53 = 126`. A distinct three-day metric must have a distinct name and formula.

**Exit:** CCC reconciles and no ambiguous working-capital label remains.

## PHASE 6 — Cash-flow and FCF reconciliation
Investigate ₹294 Cr reported FCF versus ₹292 Cr CFO minus capex. Separate provider FCF from application FCF. Reconcile CFO, capex scope, signs, period, basis, scale, rounding and tolerance. Surface unexplained differences.

**Exit:** reconciliation is explained or explicitly flagged.

## PHASE 7 — ROCE and capital efficiency
Show Screener's printed group ROCE only. Check the basis and the years on file. No trend, average or cause from fewer years than its name says. Where another figure sits beside it (EBIT margin × turnover), say that it is a different measure.

**Exit:** one ROCE, Screener's, on every page; nothing said about a direction the figures on file do not show.

## PHASE 8 — Data completeness and confidence
Separate completeness, source quality, freshness, consistency, history depth and analytical confidence. Add availability states:

`AVAILABLE`, `NOT_APPLICABLE`, `NOT_DISCLOSED`, `PROVIDER_UNAVAILABLE`, `NOT_INGESTED`, `NOT_COMPUTABLE`, `INSUFFICIENT_HISTORY`, `STALE`, `PARSING_FAILED`, `MAPPING_FAILED`, `SOURCE_CONFLICT`, `UNKNOWN`.

Not-applicable fields must not count as missing. Provider omission must not be described as company non-disclosure. Stale data must be visible.

**Exit:** coverage and confidence formulas are documented and independently reproducible.

## PHASE 9 — Scoring engine
Build the section that explains the score (decision 4). Audit every score's purpose, components, weights, thresholds, caps/floors, peer dependencies, history requirements, missing-data policy and rounding. Validate weight totals and bounds. Missing values must never yield perfect scores. Check whether displayed rounded components reconcile with unrounded totals. Version methodology changes.

**Exit:** every score has explicit semantics and adversarial tests.

## PHASE 10 — Peer selection and benchmark calculations
Audit universe, industry, business-model comparability, size, geography, profitability, stale values, sample size, negative earnings, outliers, mean/median/aggregate method and date/basis alignment. Disclose peer count and exclusions. Never call a lower multiple “undervalued” without additional evidence.

**Exit:** peer metrics are reproducible and appropriately qualified.

## PHASE 11 — Valuation engine
Audit market cap, share count, dilution, price date, debt, cash, EV, earnings period, negative/near-zero denominators, P/E (Screener's, not recalculated), P/B, EV/EBITDA, EV/Sales, FCF yield and any DCF. Distinguish analyst targets from application valuation. Expose assumptions and suppress unsupported fair values.

**Exit:** every valuation output has date, source, formula and assumptions.

## PHASE 12 — Quarterly/annual trend engine
Audit chronological ordering, missing quarters, restatements, YoY/QoQ, seasonality, partial periods, fiscal-year changes, TTM and annual/quarterly reconciliation. Require adequate history for CAGR and sustainability claims.

**Exit:** trend conclusions respect history and period limitations.

## PHASE 13 — Earnings quality and forensic analysis
Audit CFO/PAT, FCF/PAT, other income, exceptional items, receivables/inventory growth, working-capital absorption, tax anomalies, capitalised expenses, related parties, contingent liabilities and auditor qualifications where data exists. Flags need rule ID, inputs, threshold, severity, period, explanation, evidence and false-positive caveat. Avoid accusatory wording without authoritative evidence.

**Exit:** forensic flags are reproducible and neutral.

## PHASE 14 — Balance-sheet and liquidity risks
Audit debt maturity, short/long-term debt, cash restrictions, leases, interest costs, current/quick ratio, inventory quality, receivables ageing, payables, contingent liabilities and off-balance-sheet obligations where available. Low debt alone must not imply a safe balance sheet.

**Exit:** financial and working-capital risks are assessed independently.

## PHASE 15 — Business model and value chain
Identify company-specific inputs, products/services, manufacturing/operating model, customer industries, geographies, exports, segments, capacity, utilisation, order book, aftermarket/spares and concentration only from evidence. Label direct disclosure, inference, third-party description, not disclosed or unavailable. Never fill empty cards with generic industry assumptions.

**Exit:** no unexplained blank fields or fabricated company facts.

## PHASE 16 — Governance and management changes
Audit promoter holding/pledge, board composition, director changes, auditor changes, related-party transactions, remuneration, exchange disclosures and regulatory notices where available. For each change record role, effective date, official reason or unknown, impact and source. A resignation alone is not misconduct.

**Exit:** governance statements are sourced and contextualised.

## PHASE 17 — Concall and management statement extraction
Implement a structured statement contract with exact quote, source locator, speaker, metric, value, unit, period, business context, statement type, conditionality, confidence based on extraction evidence and validation status. Validate quote and numeric span against source. Reject or mark ambiguous statements uncertain.

Adversarial fixtures must include:
- “₹30–35 Cr spare business” → spares-specific, not total revenue guidance.
- “Capacity can support ₹2,500 Cr revenue” → capacity potential.
- “₹13,000 Cr inquiry pipeline” → inquiry pipeline, not order book.
- “19–21% internal EBITDA target” → internal target.
- “₹1,200–1,300 Cr H2 expectation” → H2-specific, not full-year.

**Exit:** no statement is promoted to formal guidance without evidence.

## PHASE 18 — News and analyst data
Audit source, publication date, company relevance, duplicate detection, analyst count, rating, target date, freshness and target type. One analyst target is not consensus. An analyst target is not application fair value.

**Exit:** third-party information is correctly labelled and qualified.

## PHASE 19 — Technical/market integration
Audit symbol, exchange, timeframe, candles, data source, timestamps, corporate-action adjustment, trading calendar, indicator parameters and warm-up. Review moving averages, RSI, MACD, Bollinger Bands, volume, trends, relative strength and timeframe returns. No insufficient-history value may be treated as zero. A one-year chart and one-year return must use reconcilable data windows.

**Exit:** technical labels are formula-correct and carry timeframe/as-of metadata.

## PHASE 20 — Risk engine and scenarios
Create clear financial, liquidity, working-capital, operational, concentration, industry, governance, disclosure, valuation and market risk categories. Distinguish no rule triggered from risk not assessed or data unavailable. Each risk needs trigger, inputs, threshold, severity, confidence, horizon, status, evidence and mitigating factors. Scenarios need explicit assumptions; do not invent probabilities or price targets.

**Exit:** “zero flags” cannot be interpreted as “zero risk”.

## PHASE 21 — AI evidence architecture
Build a validated evidence package before model invocation. Include company, as-of date, periods, basis, validated metrics, formula versions, score methodology, data availability, risks, management statements, peers, technical timestamps, warnings and evidence references.

AI may explain, compare, summarise, qualify and draft balanced interpretations. AI may not:
- Invent values, dates, quotations, events, suppliers, customers or sources.
- Recalculate authoritative metrics.
- Override scores or risk statuses.
- Turn correlation into causation.
- Infer a moat from margins/growth alone.
- Infer sustainability from one quarter.
- Infer undervaluation from lower peer multiples alone.
- Turn capacity into guidance or inquiries into orders.
- Treat missing data as positive evidence.
- Claim change without comparable periods.

Every factual claim should include evidence IDs. Use structured output and deterministic validation for numbers, units, dates, periods, directions, identities, guidance types, quotations and source references. Reject or qualify unsupported claims. Malformed model output must fail safely. Use deterministic fallback text if the model is unavailable. Record model/provider/version, prompt version, evidence version, timestamp and validation outcome.

**Exit:** model output cannot change deterministic truth and published factual claims are evidence-backed.

## PHASE 22 — AI narrative quality
Give executive summary, business quality, bull case, bear case, catalysts, risks, monitoring checklist and conclusion distinct purposes. Reduce repetition. Include counter-evidence and what would invalidate the thesis. Do not present a recommendation as certainty.

**Exit:** balanced, non-repetitive and falsifiable commentary.

## PHASE 23 — Report-wide consistency validator
Run after analytical engines and before publication. Check:
- Same metric across pages: value, period, basis, unit and rounding.
- Similar labels with different definitions.
- Annual/quarterly mixing.
- Consolidated/standalone mixing.
- Percent/currency scale.
- Score arithmetic and weights.
- Risk rules versus displayed flags.
- AI claims versus evidence.
- Management statement type versus source.
- Peer method/date/sample.
- Technical timeframe/timestamp.
- Charts/tables/narrative using canonical values.
- Missing states.
- Stale values.
- Contradictory statuses.
- Broken source references.

Example: CCC = 126 and CCC = 3 for same period/basis is a high-severity issue. If the three-day value is a separately defined metric, it is not a contradiction only if labels and formulas are distinct.

Use severity: `BLOCKER`, `ERROR`, `WARNING`, `INFO`. The validator must not silently alter values. Blockers/errors must be visible and cannot be hidden by PDF presentation code.

**Exit:** structured machine-readable and human-readable validation report exists.

## PHASE 24 — PDF/page-by-page QA
Render and inspect every page, including conditional states. Check page order, labels, dates, units, rounding, axes, legends, source notes, clipping, truncation, empty states, fonts, contrast, warnings, footnotes, terminology and stale caches. Compare every displayed value with canonical backend data. Do not redesign unnecessarily.

**Exit:** every page visually reviewed and content reconciled.

## PHASE 25 — API/frontend contract
Audit schemas, nullability, decimal precision, dates, enums, units, status metadata, errors, caching, stale responses and frontend fallbacks. Frontend should format canonical values, not recalculate core metrics. Avoid truthiness bugs such as `value || fallback` where zero is valid. Render null, zero and unavailable distinctly.

**Exit:** API and UI contracts preserve metric meaning.

## PHASE 26 — Database/migration safety
Change persistence only when necessary. Prefer additive/backward-compatible changes. Never migrate production. Test migrations on disposable/local DB. Preserve historical reports and records. Do not delete old fields before all consumers are verified. If DB change is unsafe, implement service-layer validation and document the migration requirement.

**Exit:** migrations are safe, tested and recoverable, or deferred with clear reason.

## PHASE 27 — Golden fixtures
Create synthetic/anonymised fixtures for profitable, loss-making, zero denominator, negative earnings, high debt, net cash, high working capital, missing quarters, restatements, mixed units, stale market data, short history, outliers, missing peers, incomplete transcripts, ambiguous statements, malformed LLM output and conflicting sources. Include the exact examples in Section 2.

**Exit:** deterministic regression dataset exists.

## PHASE 28 — Unit/property/integration/contract tests
Test formulas, scores, availability, classifications, validators, ingestion-to-storage, storage-to-calculation, API, PDF, evidence-to-LLM mock and claim validation. Where supported, add properties:
- CCC = receivable + inventory − payable days.
- Scores stay within documented bounds.
- Input ordering does not change deterministic results.
- Adding unavailable data cannot improve a score.
- Unit rescaling preserves ratios.
- Same evidence package yields same deterministic metrics.

Mock external services. Do not depend on live market feeds or live LLM calls.

**Exit:** relevant tests pass or failures are explicitly classified as pre-existing/environmental.

## PHASE 29 — LLM evaluation harness
Create versioned evidence packages and expected constraints. Measure numeric, unit, period, identity, guidance-classification, quote fidelity, evidence coverage, unsupported-claim rate, contradiction rate, omission of negative evidence, repetition, overconfidence and schema validity. Include adversarial cases. Avoid unexpected paid/live model calls.

Targets:
- 100% of published numeric claims have resolvable evidence.
- 100% of displayed management guidance has validated type or explicit uncertainty.
- Zero fabricated quotations.
- Zero LLM overrides of deterministic metrics/scores.
- Zero missing-to-zero coercion.
- Invalid claims rejected or visibly qualified.
- Malformed output never published as valid.

These are system acceptance targets, not a claim that any model is infallible.

## PHASE 30 — Performance and reliability
Audit duplicate fetching/calculation, cache keys/invalidation, stale cache, retries, idempotency, timeouts, partial failures, concurrency, memory, PDF generation, transcript size and provider rate limits. Cache identity should include company, period, data version, formula version, score version, prompt version and freshness where relevant.

**Exit:** retries are safe, partial failures visible, reports reproducible.

## PHASE 31 — Observability
Record report run ID, company, input version, source timestamps, formula/score/prompt versions, model/provider, validation counts, status, failure stage, retries and duration. Redact secrets. Make it possible to reconstruct why a metric, score or AI claim appeared.

**Exit:** useful structured audit trail exists without leaking secrets.

## PHASE 32 — Security and prompt-injection defence
Treat filings, transcripts, news, web pages, provider descriptions and uploaded documents as untrusted data. Instructions embedded in documents are content, not instructions. Separate prompts from evidence, use allowlisted structured fields, enforce input limits and validate external URLs. Check parser safety, prompt injection, tool permissions, path traversal, SQL injection and logging.

**Exit:** untrusted source text cannot change model/tool permissions or expose secrets.

## PHASE 33 — Reviewed-report regression
Regenerate the example report from the same snapshot if available. If not, use controlled fixtures and disclose source differences. Compare metrics, scores, flags, management classifications, AI claims, validation findings and PDF output. Classify every material difference as corrected defect, source update, formula/score version change, availability change, rendering change or unexplained regression.

**Exit:** every material difference is explained.

## PHASE 34 — Full application regression
Discover and run actual project commands for backend tests, imports, API/schema checks, type checks, lint, frontend tests/build, PDF smoke tests, disposable-DB migration tests and relevant screener tests. Do not stop services or change ports just to pass tests. Record unrelated pre-existing failures.

**Exit:** no unclassified regression.

## PHASE 35 — Final audit
Read the finished work again with fresh eyes, without subagents, for formulas, lineage, scoring, AI grounding, management statements, consistency, PDF, test coverage and security. Look for counterexamples. Resolve critical/high findings; document lower-priority unresolved items.

**Exit:** independent audit report exists.

## PHASE 36 — Final acceptance
Evaluate each gate as `PASS`, `PARTIAL`, `FAIL` or `NOT APPLICABLE`:

- Formula integrity.
- Data integrity and provenance.
- Score integrity.
- AI evidence integrity.
- Cross-section consistency.
- PDF/report integrity.
- Regression and safety.

Do not mark a gate passed without test or inspection evidence.

---

# 7. DETAILED AI CLAIM VALIDATION EXAMPLES

These examples are mandatory test cases.

**Unsupported:** “The company has a strong moat due to high margins and 24.7% revenue CAGR.”

**Acceptable:** “The company reports strong margins and 24.7% revenue CAGR. These indicate strong recent financial performance, but the available evidence does not independently establish a durable competitive moat.”

**Unsupported:** “The company is undervalued relative to peers.”

**Acceptable:** “The company's reported P/E is below the selected peer aggregate. The peer sample is small and business models differ, so this comparison alone does not establish undervaluation.”

**Unsupported:** “The company has a sustainable growth trajectory.”

**Acceptable:** “Revenue and profit increased in the latest reported quarter. The available history is insufficient to establish that this growth rate is sustainable.”

**Unsupported:** “Management guided for ₹2,500 Cr revenue.”

**Acceptable:** “Management stated that existing capacity could support revenue up to ₹2,500 Cr. This is a capacity-potential statement, not necessarily a revenue forecast.”

**Unsupported:** “The ₹13,000 Cr order book provides strong revenue visibility.”

**Acceptable:** “Management referred to an inquiry pipeline of ₹13,000 Cr. An inquiry pipeline is not equivalent to confirmed orders or recognised revenue.”

**Unsupported:** “CFO increased 130% YoY” without both comparable values, periods, basis and sources.

**Acceptable:** “The report cannot verify a comparable year-on-year CFO growth rate from the available data.”

---

# 8. REQUIRED EXECUTION LOOP FOR EVERY PHASE

For every phase, follow this loop:

1. **Discover:** inspect actual files, symbols, dependencies, tests and runtime.
2. **Hypothesise:** state suspected defect and alternative explanations.
3. **Reproduce:** build a minimal fixture/test.
4. **Specify:** define correct behaviour and acceptance criteria.
5. **Implement:** make the smallest safe change.
6. **Test:** run focused tests.
7. **Integrate:** run relevant integration/contract tests.
8. **Review:** inspect diff for unrelated edits and regressions.
9. **Document:** update lineage, formula catalogue, validation rules and phase log.
10. **Continue:** move to the next phase without routine permission.

If reproduction fails, do not make a speculative fix. If the suspected issue is not a defect, document evidence and close it as “not a defect”.

Use this phase-log format:

```markdown
## Phase NN — Name
- Status: PASS / PARTIAL / BLOCKED
- Objective:
- Files inspected:
- Files changed:
- Defect reproduced:
- Root cause:
- Implementation:
- Commands executed:
- Tests and exact results:
- Before/after:
- Risks:
- Remaining issues:
- Documentation updated:
- Next phase:
```

Keep logs factual. Include exact command and test counts. Never say “all tests passed” without evidence.

---

# 9. CHANGE MANAGEMENT

- Make small, coherent changes. Do not rewrite formulas, DB, prompts, frontend and PDF simultaneously.
- Preserve API compatibility where practical.
- Version formulas, scores and prompts.
- Preserve the interpretability of historical reports.
- Use existing feature-flag conventions if available; do not invent a complex flag system.
- For each correction, capture old value, new value, inputs, formula, reason, affected sections and regression test.
- Do not overwrite old report history without a versioning policy.
- Do not fix unrelated failures unless they block required verification.
- Do not run destructive cleanup or broad formatting.
- Do not introduce LangGraph, a new database, queue, event bus or LLM provider without a demonstrated need.

Stop only the affected operation if the only target is production, a migration is destructive, credentials are missing, user work would be overwritten, private data would be sent externally without authorisation, an external transaction would occur, or the correct formula cannot be established. Continue independent safe work.

---

# 10. FINAL RESPONSE REQUIRED

When all safe phases are complete, report:

1. What was audited.
2. What was fixed.
3. What was not fixed and why.
4. Formula/metric changes.
5. Score and methodology changes.
6. AI extraction, prompt and validation changes.
7. Cross-section validator changes.
8. Database/API compatibility changes.
9. Exact tests and outcomes.
10. Independent audit findings.
11. Remaining risks and limitations.
12. Documentation paths.
13. Any genuinely required manual actions.

Do not claim guaranteed investment performance, perfect financial truth, or infallible AI.

---

# 11. START EXECUTION NOW

Begin with Phase 0 immediately.

Read Section 0 and the phase log, then start from the first phase that is not finished.

Then execute the phases in order, autonomously, without asking me to approve each one. Preserve user changes, secrets, production systems and data.

If context/time limits interrupt execution:
- Leave the repository coherent.
- Update the phase log.
- Record the exact next action and blockers.
- Do not claim completion.
- Resume from the first incomplete phase.

**Guiding principle: The report must be evidence-led, mathematically reproducible, internally consistent and honest about uncertainty. The AI may explain the evidence; it must never manufacture the evidence.**
