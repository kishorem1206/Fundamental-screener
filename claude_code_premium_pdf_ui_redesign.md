# KISHORE STOCK SCREENER — PREMIUM RESEARCH PDF DESIGN SYSTEM
## Autonomous UI-only implementation specification

### 0. Mission

Upgrade the existing Deep Analysis PDF generator into a premium, restrained, highly readable institutional research publication. It should look exceptionally polished across every company and sector without changing the meaning or content of the research. Approach this as a reusable document-design-system and print-layout engineering task, not as a new financial-analysis project.

Reference artifacts:
- Latest visual baseline: FA_LCL_FA-2026-000146.pdf (Lohia Corp, 26 pages, 18 numbered sections).
- Previous visual reference: FA_LCL_FA-2026-000145.pdf (26 pages).
- Use the latest approved report's exact frozen payload as the content baseline. If the repository has a newer approved version, document and freeze that version instead.
- Previous PDFs are design references, NOT authoritative inputs for recalculating finance or silently reverting the latest report.
- The page references below refer to the latest 26-page PDF. Implement by semantic section ID and content type, not hardcoded page number or company.

Execute sequentially, autonomously, without asking for approval between phases. For each phase: inspect, implement, test, render, visually inspect, fix, rerender, document and then advance. Phase completion requires its gates to pass. If a gate fails, diagnose and repair within UI scope; do not waive it to claim completion. If there is an actual permissions, secret, data-loss, missing-source, or infrastructure blocker, stop only the blocked action, document it and continue independent phases where safe. Never deploy production changes or overwrite the only existing report without authorization.

## 1. NON-NEGOTIABLE CONTENT LOCK

This is UI-only. Nothing analytical may change. Use the existing renderer inputs and existing logic as the source of truth.

Preserve exactly:
- Every report title, section heading, subsection heading, score label, description, note, paragraph, quote, date, period, currency, unit, sign, punctuation that conveys meaning, and legal disclaimer.
- Every financial value, displayed precision, ratio, percentage, data-quality value, confidence value, score, subscore, applied weight, contribution, risk flag, status, diagnostic, provenance label, benchmark, source, peer identity, and chart datapoint.
- Every table row and column, semantic row ordering, section ordering, chart title, axis unit, series meaning and legend mapping.
- Every AI sentence, confidence qualification and attribution in the frozen report. Missing AI text must remain missing. Never call any AI model to rewrite report copy during a UI change.
- All unavailable/missing/not-measured fields and the reason each is unavailable. An unavailable value is not zero.
- All Screener-reported metrics and their source labels, including printed P/E and ROCE. Do not recalculate or replace them.
- All existing relationships between metrics and definitions, including working-capital days and cash conversion cycle, reported versus calculated ROCE, and alternative FCF definitions.
- Overall score, every subscore, and every weighting. Do not create an Investment Attractiveness score, recommendation, buy/sell label, or additional conclusion.
- Table values, chart series, visible data labels, tooltip-equivalent explanatory text, and chart accessibility data.
- All 18 numbered research sections and all their content. Page numbers may change through natural pagination; section numbers and headings may not change.

Permitted:
- Fonts, colours, visual tokens, grid, padding, whitespace, borders, backgrounds, line weights, chart styling, table styling, layout, page breaks, responsive print flow, vector quality, typography, header/footer positions and page-navigation treatment.
- Display existing data in visual components (e.g. score bars or aligned metric comparison panels) only when exactly the same already-present value and scale are used. Avoid duplicate facts or misleading emphasis.
- Adjust plot ticks and formatting only to improve readability, preserving axis semantics/units and all substantive existing labels and data. Do not change financial precision or plot data.
- Move a block to the next page, preserving order, association and the actual content. A repeated table header or running section label is permissible navigation, not a new analytical heading.

Forbidden:
- Data fetching, refresh, changes to financial engines, formulas, scoring, industry classification, Screener source precedence, model prompts or AI pipeline, database or financial business logic.
- Recalculating, re-rounding, reclassifying or paraphrasing the frozen content.
- Omitting a row, replacing text with an ellipsis, changing heading wording, hiding a caveat, inserting filler, replacing unavailable values with decorative representations, or inventing facts.
- Copying a third-party proprietary research report exactly. Create a distinct Kishore visual language.
- Adding generic market photography, stock icons, glassmorphism, decorative gauges for every metric, large gradients, drop shadows, badges or editorial numbering beyond existing section labels.

### Reference examples and regression traps
Earlier PDFs show differences that are NOT visual-only changes: old data quality 77.8% and confidence 61.7% vs latest 78 of 100 and 62 of 100; old P&L master score 90.62/100 vs latest 90.6/100; old price chart title “Price, trailing 1 year” vs latest title “Price since 30 July 2026, the first day on file”; old AI block said no commentary vs latest populated commentary. The latest report also has revised quarter data and wording. Do not interpret this as authorization to change content now. Freeze the chosen approved payload and ensure the new PDF matches it, not a mixture of previous versions. Record pre-existing analytical anomalies separately without fixing them in UI work.

Examples of frozen latest values: 80.4/100 overall; 88.6 profitability; 92.4 cash flow; 77.9 balance sheet; 58.6 efficiency; 63.6 valuation; growth not measured; P/E 22.20x; Screener ROCE 43.8%; working-capital days 3; cash conversion cycle 126; FCF ₹294 Cr and alternative ₹292 Cr where already displayed. These examples are only regression fixtures for Lohia, never hardcode them into a template. Preserve precision exactly as the renderer baseline provides.

## 2. Technical workflow and tools

1. Read repository AGENTS.md, CLAUDE.md, existing project skills, renderer docs, scripts, configuration, test conventions, and existing design tokens. Use the current stack (HTML/CSS + Chromium/Playwright, React PDF, WeasyPrint, or another renderer as found); don't migrate frameworks just for appearance.
2. Inventory available Claude Code skills, MCP tools, hooks and subagents. Use existing PDF/rendering, frontend-design, accessibility, testing and code-review skills where applicable. If a browser inspection tool is available, use it. Do not invent installed skill names or tool calls; document equivalents actually used.
3. Use Git diff/status to distinguish pre-existing edits. Restrict patches to PDF presentation components, style tokens, assets and visual regression tests. Do not reset unrelated work.
4. Use a render command to generate baseline and post-change PDFs deterministically from a frozen snapshot. Use Playwright/Chromium or the existing renderer, PDFinfo, pdftotext, PyMuPDF or equivalent for extraction, page dimensions, page images and bounding-box checks. Use available image comparison tooling for contact sheets and regression images. Use no browser network or live quote refresh.
5. Where subagents are available, assign independent tasks with explicit read-only or isolated ownership: (a) design-system review, (b) PDF pagination/renderer review, (c) data and text parity audit, (d) chart/table accessibility review. Ask each for a checklist, evidence, affected files, risks and test cases. Main agent owns integration and final decisions. Don't have multiple agents overwrite the same files.
6. Hooks: use existing hooks if available and non-destructive. Add a project-appropriate visual regression or report-content parity check to test scripts/CI only where authorized. Avoid global hooks, expensive automatic data refreshes, secret access, duplicate hook entries or hooks that change financial content. A post-edit test should run only checks relevant to modified renderer files. A final verification script must fail on content or visual-gate violations.
7. LangGraph is NOT needed for deterministic print styling. Use it only if an already-existing, relevant workflow requires it; no new orchestration framework for this task.
8. Keep a progress file (e.g. docs/pdf-ui-redesign-progress.md) with phase number, files edited, checks, screenshots/test outputs, outstanding defects. Do not overwrite the original financial master prompt.
9. If a command, skill or tool is unavailable, use a safe equivalent and record it. Do not claim a test was run if it was not.

## 3. Original visual design direction

Theme: forest-green institutional editorial research.
- Canvas: warm ivory #F8F6F0 (test print output; choose slightly lighter for fine text if necessary).
- Header/cover: deep forest #12382F.
- Primary chart/positive measured signal: #275D4D.
- Main text: #202C29.
- Secondary text: #4E5C56, not faint grey.
- Accent: restrained muted gold #A68747; use dark gold for small text on light backgrounds.
- Divider: #DADFD6.
- Table-header surface: #EFEEE6.
- Risk: dark muted burgundy #843E3A.
- Missing/neutral: #59625E; distinguish through explicit label or line style, never only colour.
- White/ivory panel #FDFBF6 where needed.

Token names should express role, not hardcode meaning such as low valuation = positive. Do not treat descriptive classifications or low multiples as recommendation signals. Protect provenance types with consistent text markers.

Typography: two font families maximum. Prefer existing legally usable embedded fonts, e.g. a refined serif for editorial headings (Source Serif 4 or equivalent) and a clear sans for body/data (Inter or equivalent). If current fonts are suitable, keep them. Verify ₹, ×, arrows, en/em dashes, superscripts, mathematical characters and tabular lining numerals. Avoid font downloading in offline render paths. Use font subsets/embedding as supported by the existing engine; test missing glyphs and extraction.

A4 portrait starting specification (tune after render):
- Side margins 15–18 mm, top/bottom safe margins 15–18 mm.
- Modular 12-column grid; two columns with 5–7 mm gutters; long prose can span both.
- Base spacing scale: 4, 8, 12, 16, 24, 32, 40 pt.
- Company title 32–38 pt; score 30–36 pt; section headline 17–21 pt; subsection 11–13 pt.
- Body 10–10.5 pt with 1.35–1.5 line-height; aim 9.5–10 pt for table body; table headers about 8.5–9 pt; captions/footnotes about 8.5–9 pt. No clipping or invisible text. Prefer additional pages over indiscriminate shrinking.
- Numeric cells tabular, right-aligned; dates/units consistently aligned; identifiers and text left-aligned.
- Flat planes, fine rules, subtle tonal surfaces, no large shadows.
- Use the existing section number and heading as the hierarchy; never add ornamental numbers.
- Footer page X / Y must reflect actual total. Running header company name and existing report label only; optionally use an existing exact section title as a running continuation aid.

Never interpret suggested sizes as a mandate to clip or force 26 pages. Let content determine page count. Balance whitespace against readability; do not fill empty space with fabricated facts or images.

## 4. Page-by-page and section-by-section design requirements

These are semantic templates, not 26 one-off Lohia hardcoded layouts. Use relative order, flexible heights, and legal break points.

| Latest page(s) | Section / content | Required presentation |
|---|---|---|
| 1 | Executive view | Keep deep-green masthead, editorial company title, existing single prominent hero score ring; score and rating repeated elsewhere must remain but visually subordinate. Integrate existing six KPI fields as a 3×2 grid with equal rhythm, aligned values and adequate space. Preserve all AI text, period/source and disclaimer. Ensure small gold/date labels are readable. |
| 2 | Executive charts / business operations | Price chart full-width, more legible ticks, restrained line with distinct end point only if based on existing data. P&L waterfall with clear connector lines, visible negative changes and zero/baseline. AI bottom line as a subdued callout; section 02 heading stays with meaningful first content. |
| 3 | Sector metrics and company overview | Right-aligned numeric columns, readable peer place/status, exact provenance markers. Order-book risk emphasized via label plus narrow rule, not overly saturated row. Keep all unmeasured-metric reasons and overview readable; add generous leading to paragraphs. |
| 4 | Quarterly momentum | Four equal KPI panels; long quarter comparison values can wrap deliberately. Maintain actual sales/margin scale and distinguish dual axes, bars and line styles. Margin trend and what changed in two columns, not trapped in tiny boxes. |
| 5 | Trailing quarters / financial trajectory | Keep table heading with all applicable rows and repeated headers on breaks. Preserve row dates and all OPM/PAT flags. Balance annual chart with ROCE table; missing years remain missing; no standalone point interpreted as trend. |
| 6 | Annual KPIs / EPS / P&L cascade | Improve metric-strip size, axis labels and numeric waterfall labels. Avoid enormous chart canvas for two EPS bars. Distinct totals and deltas; maintain all data/units. |
| 7 | P&L quality | Feature master score with an aligned, full-width or balanced score table; give core profit share, margin quality, corporate structure, operating leverage and diagnostic notes separate readable blocks. Allow longer notes to flow wide. Preserve every existing explanation. |
| 8 | Balance sheet / working capital | Feature debt/equity, net cash and printed ROCE by typography. Differentiate the existing cash conversion cycle and working capital days using labeled, equally readable comparison blocks, not a shared unit-free gauge. Keep definitions with their values. The existing 43.8% vs 32.1% explanation stays intact. Use available page height for increased size. |
| 9 | Balance sheet coverage / cash flow | Present checked vs uncheckable rules and coverage denominator distinctly, then give CFO reconciliation and FCF definitions sufficient width. Keep the classification and caution near the numbers. Never blur ₹294 Cr and ₹292 Cr. |
| 10 | Cash-flow diagnostics / overall score | Balanced investing/financing, risk flags, forensic patterns and coverage blocks. Overall score table should show category score, applied share and points as separate aligned columns. Use only existing values for score bars. Keep the overall score and explanatory note with the complete table. |
| 11 | Growth/profitability/cash-flow score detail | Use extra vertical space for larger type, clearly labeled not-measured growth, metric figure/score/share/points alignment. Each measured category has the existing average, adjustment and final score visible without confusion. |
| 12 | Balance sheet/efficiency/valuation scores | Same score-detail component; visually distinguish raw average vs penalty/adjustment vs final score. Use available height to improve legibility. Preserve all row rules, scores, shares and points. |
| 13 | Scoring & multiples | Radar and applied weight chart on a balanced grid, with labels large enough to read and exact existing legend. Missing growth excluded / marked exactly as baseline, never zero. Make weight units clear; avoid similar colours that cannot be distinguished. Peer multiple comparisons aligned below. |
| 14 | Valuation lenses / peer ROCE scatter | Design all unavailable methods as complete neutral rows with reasons. No estimated fair value. Increase scatter label legibility, prevent overlap; never plot an absent company datapoint or invent star markers. |
| 15 | Peer scatter / relative performance / table | Improve label collision handling, use existing data and axes; differentiate relative-price lines with restrained palette and line style, company line prominent only where it exists. Repeat all legend labels. Anchor company row without implying a recommendation. Move a complete block to next page if necessary. |
| 16 | Sector comparison / business details | Avoid making table columns unreadably narrow. Allow natural wrap or an appropriate wide-table layout. Two existing business-detail columns should remain legible including subsidiaries, segments and missing-data caveats. Acquisitions/goodwill amounts aligned. |
| 17 | Governance / ownership / industry drivers | Clear board name/role columns, preserve dates and roles. Format board changes as existing dated records with aligned dates; ownership as a compact table. Section 13 heading stays with industry drivers. |
| 18 | Industrial output and macro context | Increase table row padding, data/note type size, preserve source/date for every series. Distinguish company operating figures, management quote and external macro data through existing labels. Can use controlled whitespace, no decorative chart if it would imply new analysis. |
| 19 | Market performance / technical position / risk | Clear stock vs benchmark columns, readable trend timeframes and no-data statuses. Treat risk block as existing risk label and explanation with restrained border; do not conflate technical screen labels with recommendations. |
| 20 | Catalysts / risk register / guidance opener | Balanced catalyst table and disclosures; existing labels visible, not oversized coloured decorations. Section 15 title and latest-call metadata together with substantive content. Use roomy two-column management summary. |
| 21 | Management tone / guidance table | Topic/tone in aligned table, then guidance quotations in wide readable column. Preserve statement type, period, attributed speaker, tone and since-last-call columns. Prevent quotes or rows from accidental truncation. |
| 22 | Continuing guidance / external news | Repeat original table headings and ensure multi-line quote columns, no ellipsis and clean page break. Preserve every statement and source metadata. News section begins with meaningful complete block, not stranded heading. |
| 23 | News continuation / AI analysis | When pagination permits, keep remaining news within its section; if continuation is necessary, use unobtrusive existing running title. Distinct AI content treatment, readable disclaimer and validation notes. Avoid a huge uniform beige container that makes all paragraphs equally prominent. |
| 24 | AI scenarios | Bull/bear equally prominent, aligned two-column groups with restrained role colours; existing thesis and uncertainties, disconfirmation, risks, catalysts and watch items each distinct. Do not turn either case into a forecast or recommendation. Use available page area to increase reading comfort. |
| 25 | Methodology and sources | Provenance legend/source register parallel but comfortably readable. Separate data reliability tests with aligned labels, values, statuses, then preserve confidence/data-quality formulas intact. |
| 26 | Cross-check / disclaimer | Keep all printed cross-checks and distinct metric definitions together with disclaimer. Avoid a near-empty spill page when a legal, legible placement near preceding methodology is possible. If content requires a final page, make a purposeful verification appendix using existing content only, not new charts or fake decoration. |

## 5. Reusable components

Implement or refine the existing equivalents rather than duplicating render paths:
- ReportShell / PrintPage / Masthead / RunningHeader / RunningFooter
- SectionHeading / ContinuationHeading / SectionBlock / TwoColumnBlock
- HeroScore / MetricGrid / MetricCell / LabeledValue
- DataTable / ScoreBreakdownTable / ScoreTotalRow / ProvenanceLabel / MissingValue
- ChartFrame / TimeSeries / FinancialWaterfall / PeerScatter / WeightAllocation / ScoreRadar
- Existing note, risk, catalyst, AI commentary, quotation and disclaimer components
- GuidanceTable with safe row wrapping and repeated headings
- SourceRegister / DefinitionComparison / CrossCheck

Check component behavior with empty, single and long datasets and long company names. No component may rely on an exact 26-page count or fixed company text.

## 6. Autonomous phase plan

### Phase 01 — Discover renderer and baseline
Locate actual report generator and PDF export route, data model, style assets and existing tests. Freeze data and approved text. Save exact baseline PDF and hash, semantic manifest, chart-series manifest and full-page screenshots. Record page dimensions, fonts, text size distribution and page count. Gate: repeat baseline generation from same frozen input; explain any non-deterministic metadata before proceeding.

### Phase 02 — Content parity contract
Build deterministic snapshots from renderer inputs and rendered logical content, not from live APIs. Hash normalized canonical JSON for finance and text separately. Compare values, formatted strings, headings, row identities, chart series, sources and AI text. PDF extraction may normalize layout whitespace and ignore page count/running furniture; preserve minus signs, decimals, headings, quotes, units and source attribution. Compare by semantic block/row, not naive global token sorting. Gate: tests pass unchanged baseline and fail deliberately mutated amount, date, missing-value label, source, quote, chart value, precision and heading.

### Phase 03 — Design tokens and print styles
Centralize palette, typography, spacing, grids and chart/table style constants; retain print background and font embedding. Gate: test color contrast and grayscale readability, all glyphs, long names, correct A4 sizes.

### Phase 04 — Shell, cover, header and footer
Implement page 1 and reusable page furniture. Gate: first-page and continuation layouts readable; no footer overlay or lost existing content.

### Phase 05 — Section hierarchy and editorial layout
Refine existing section titles, rule lines, subsection headers, label/value alignment and typographic hierarchy. Gate: all 18 headings and their exact text in order; no orphan headings; no decorative new headings.

### Phase 06 — Tables
Apply one reusable financial table theme across statement, score, peer, governance and macro tables. Keep horizontal rules subtle; full-width rows stable; numeric columns tabular. Gate: all cells and rows identical, no clipping/ellipsis, repeated original headers on breaks, minimum type sizes except documented constrained annotations.

### Phase 07 — Chart system
Rebuild visual styling, not data. Ensure lines and markers distinguish peers in color and grayscale, axes and units readable, chart labels fit, charts vector where renderer supports it, no visible raster blur. Each chart renders from unchanged serialized chart inputs. Gate: data/legend/title parity; test positive/negative, one/two points, missing growth, dense peers, long names, zero, negative values, and no-data.

### Phase 08 — Executive summary and operations
Apply page 1–3 requirements, preserve distinct deterministic score vs data quality/confidence vs AI commentary. Gate: complete cover and source/disclaimer; sector labels and figures unchanged.

### Phase 09 — Quarterly and historical performance
Apply page 4–6 requirements. Gate: one/two/many years, missing quarters, multiple series and fiscal-year labels work; any existing count inconsistency is recorded, not changed.

### Phase 10 — P&L, balance sheet and cash flow
Apply page 7–10 requirements. Gate: visually distinguish existing metric definitions and all warning/coverage statuses; no financial-engine diff.

### Phase 11 — Full scoring detail
Apply pages 10–13 requirements. Use consistent score/subscore hierarchy with existing category figure, metric rule, score, share, points, weighted average and final score. Gate: all displayed scoring values exact, missing growth preserved, no recommendation score.

### Phase 12 — Valuation and peer comparison
Apply pages 14–16 requirements. Gate: unavailable means unavailable; charts do not substitute null with zero; long peer names fit; annotations and explanations preserved.

### Phase 13 — Business, governance and industry context
Apply pages 16–19 requirements. Gate: all names/roles/dates/ownership, sector and market values and sources preserved; no orphan section titles.

### Phase 14 — Risk and management guidance
Apply pages 19–22 requirements. Gate: categories and statuses unchanged, all quotes, dates, periods, tones and labels included; no orphaned heading or cut quote row.

### Phase 15 — News and AI analysis
Apply pages 22–24 requirements. Gate: supported user-facing content exactly frozen; no new AI generation, no invented recommendation, balanced bull/bear, all caveats present and distinguishable.

### Phase 16 — Methodology, sources, cross-check
Apply pages 25–26 requirements. Aim to avoid unnecessarily near-empty appendix page if legibility permits. Gate: complete definitions/source/report ID/disclaimer; all methodology text visible and accessible.

### Phase 17 — Pagination engine
Audit semantic break opportunities, widow/orphan control, keep-with-next, table header repetition, wide/long tables, natural block splitting. Avoid a global break-inside:avoid that strands large blocks; split only at legal boundaries, not mid-quote when possible. Don't fix density with 7pt type everywhere. Gate: no clipped page bodies, overlapping text, duplicate/missing substantive content, blank pages or orphaned headings. Short concluding pages allowed only when unavoidable or when purposeful. No forced page count.

### Phase 18 — Stress test across report shapes
Use existing offline fixtures covering different industries, short/long names, missing/complete histories, negative profits and FCF, large financial amounts, many peers and rows, very long management quotes, no quotes, unavailable valuations, complete/incomplete AI, multiple risk flags and no risks. Include Lohia as regression fixture only. Run all 36 industry templates if already available locally as offline fixtures; if not, explicitly record tested subset and missing fixtures, never claim coverage not exercised. Gate: no hardcoded Lohia-specific assumptions; content parity every fixture.

### Phase 19 — Visual QA and accessibility
Render every page of every chosen golden fixture at 120–150 DPI plus full-resolution inspection for dense pages. Create contact sheets and review at 100% view and typical print size. Check alignment, chart text/labels, color contrast, color-independent status, currency glyph, thin strokes, safe margins, reading order and extraction. Use WCAG-like contrast targets (4.5:1 normal text, 3:1 large text/nontext where applicable); do not claim formal PDF accessibility compliance unless tested. Detect unexpected overflow with geometry/layout checks; manually inspect chart label collisions. Gate: no unintended overlap, clipping, illegible footnotes or lost content. Fix and rerender failures.

### Phase 20 — Final parity, integration and delivery
Run all existing relevant tests plus new parity/visual tests; final render from exact frozen payload. Verify input payload hashes unchanged, formatted source strings and every field/row/quote/heading unchanged, chart series exact, page count correct, and renderer diff is presentation-only. Confirm PDF opens and every page inspected. Report any unavoidable layout changes, exact new page count, baseline and final checks, test counts, changed files, screenshots/PDF paths and any unresolved blocker. Save final sample as a distinct file; do not overwrite baseline. No production deploy unless separately requested.

## 7. Acceptance checklist

- [ ] Latest approved input manifest frozen before first edit.
- [ ] All core business logic, finance code, data source precedence, AI prompts and scoring unchanged.
- [ ] All existing report headings/subheadings and content preserved in semantic order.
- [ ] All financial values and displayed decimal precision unchanged.
- [ ] All source labels, footnotes, quotes, statuses and caveats intact.
- [ ] Every table cell/row and all chart datapoints verified against baseline.
- [ ] All unavailable information stays unavailable, with original rationale.
- [ ] Report has a recognizable coherent premium identity.
- [ ] Both dense and sparse pages optimized for legibility, not artificial fullness.
- [ ] No unintended clipping, overlaps, footer collisions, blank pages or orphaned headings.
- [ ] Charts are readable in colour and grayscale at normal print size.
- [ ] Every rendered page inspected; screenshots/contact sheets produced.
- [ ] Multiple offline industry/data-completeness scenarios tested and documented.
- [ ] All tests pass or blocked checks explicitly disclosed; no fabricated successes.
- [ ] Original PDF retained, revised PDF separate, page count disclosed.
- [ ] No new investment recommendation or score.
- [ ] Phase log and final change summary complete.

Begin Phase 01 now. Proceed phase-by-phase without waiting for intermediate user approval. Prioritize immutable financial and analytical content over cosmetic ambitions; if prettier styling conflicts with content fidelity, content fidelity wins.
