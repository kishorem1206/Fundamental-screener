# Post-implementation audit: report FA-2026-000145 (Lohia Corp)

26 December 2026. Each finding was reproduced, traced to its code, fixed there and given a test. Nothing is committed, no saved report was
re-run, and no score weight or threshold was changed. Pages are those of the audited 26-page PDF.

## Result

| | |
|---|---|
| Findings | 24, all fixed (F22 by the user's decision, 26 December 2026) |
| Repeated figures, worked out with today's code | 52 companies, no figure with two values |
| Pages looked at after the fixes | Lohia (as after a re-run), Tanla and HDFC Bank: every page, then again after the new design |
| AI commentary | run live on the free model for Lohia and Tanla; both answered on the first try and unsupported lines were removed |
| Saved reports | still hold the figures of their own day; they say so at the top until they are run again |

## Asked for in the audit

### F01 Earnings quality index
- **Where, shown:** p7, P&L quality. 1,717 ÷ 1,728 = 99%, "High quality".
- **Expected:** how much of the profit comes from the business. Sales ÷ total income says nothing about profit.
- **Source fields:** operating profit, depreciation, interest, profit before tax, other income, one-off items.
- **Code:** `pl_intelligence/earnings_quality.py::compute_eqi`, `cascade.py`.
- **Root cause:** the formula compared sales with sales plus other income.
- **Correction:** core profit share = (operating profit − depreciation − interest) ÷ profit before tax. Lohia: 254 ÷ 265 = 96%. A missing line gives "unavailable".
- **Tests:** `test_pl_intelligence_earnings_quality.py` (10 cases: large other income, one-off gain, operating loss with a profit, missing lines, loss year).
- **Limits:** Screener gives other income as one line, so its parts are not split.

### F02 Free cash flow: two figures
- **Where, shown:** p10 and p12. 294 beside 292, FCF/PAT 152.3%, "Insufficient data".
- **Expected:** each figure under its own definition, and the difference explained.
- **Source fields:** Screener's free cash flow, cash from operations, fixed assets bought, fixed assets sold, net profit.
- **Code:** `cash_flow_intelligence/fcf.py::compute_fcf`, `cash_ratios`.
- **Root cause:** Screener's figure adds fixed assets sold and the app's did not. That was not said. Screener's definition was found from 1,003 company-years; 977 match within ₹2 Cr.
- **Correction:** the printed figure is used everywhere. The other stands beside it with its formula. "Insufficient data" now reads "needs 3 years of cash flow, 2 on file".
- **Tests:** `test_cash_and_capital_records.py` (missing capital spending is not nil; no figure is put in the place of a missing one).
- **Limits:** none known.

### F03 Overall score 80.5 and 80.4
- **Where, shown:** p11 to p15.
- **Code:** `scoring.py`, `score_refinement.py`, `score_breakdown.py`.
- **Root cause:** parts were rounded before they were added.
- **Correction:** full precision inside, one decimal when printed, the same figure everywhere.
- **Tests:** `test_score_breakdown.py` (made-up figures for every sector add up), `test_consistency_and_data_quality.py`.
- **Limits:** none known.

### F04 ROCE 43.8% and 32.2%
- **Where, shown:** p5, p6, p9. 43.8%, and 15.7% × 2.05 = 32.2%.
- **Source fields:** Screener's ROCE; profit before tax, interest, net worth, borrowings; operating profit after depreciation, total assets, current liabilities.
- **Code:** `balance_sheet_intelligence/roce.py::roce_bridge`.
- **Root cause:** two measures under one name. Screener takes profit before tax and interest over average equity and borrowings. The split takes operating profit over September's total assets less current liabilities.
- **Correction:** ROCE is Screener's figure only. The split is named as what drives it, and the page says why the two differ. They are not made equal.
- **Tests:** `test_cash_and_capital_records.py`.
- **Limits:** Screener does not publish its formula. The reading here gives its figure within 2 points for 87% of 34,662 company-years; otherwise the page says it was not reproduced.

### F05 Working capital: 3 days and 126 days
- **Where, shown:** p3 "3 days, EXCELLENT"; p9 126 days.
- **Code:** `working_capital.py::compare_measures`, `whole_measure_reading`, `filed_cycle`; `peer_rank.py::status_label`.
- **Root cause:** two measures with like names. The 3 days also nets off customers' advances and short loans.
- **Correction:** both are shown with their rules. The 3 days is marked LOW, not EXCELLENT, and the page says advances and other dues pay for the 123 days between them. Ten companies showed two cycles, one without supplier days; they now show one.
- **Tests:** `test_cash_and_capital_records.py`, `test_figure_rules.py`.

### F06 Peer percentiles
- **Where, shown:** p3, p15 to p17. Lowest P/E of six = "17th percentile, EXCELLENT"; highest of six = "100th".
- **Code:** `calculations/peer_rank.py`, used by the pipeline, the P&L section and the page.
- **Root cause:** the company was counted among its own peers, and low multiples were graded as good.
- **Correction:** the share of peers it stands ahead of; each metric has its own direction; a multiple is only high or low. The page prints the place ("3rd of 7"). Fewer than three peers give no place.
- **Tests:** `test_peer_rank.py` (both directions, ties, missing, negative, outlier, small groups, 400 random groups).
- **Limits:** the order of a small group says little; that is why the count is printed.

### F07 Technical readings with no data
- **Where, shown:** p21. No 200-day average, trends "No data", volume 26%.
- **Code:** `reporting/research_more.py::trend_table`, `ResearchCards.tsx`.
- **Root cause:** the reason for a missing reading was not kept.
- **Correction:** "102 daily prices on file; a 50/200 average needs 205". The volume average is named (30 days). RSI, MACD and the 50-day average were worked out again by hand from NSE closes and match.
- **Checked later the same day:** the relative strength, CANSLIM and Combined readings, see "The three readings, worked out another way" at the end.

### F08 Call statements
- **Where, shown:** p23 and p24. What the plants could make, inquiries and one product line stood beside guidance.
- **Code:** `interpretation/guidance_sense.py`, `concall_report_data.py`.
- **Root cause:** every remark about the future was called guidance.
- **Correction:** each row has a kind, scope, period, speaker and quote. ₹2,500 Cr is "what the plants could make", ₹13,000 Cr is "inquiries, not orders", ₹30–35 Cr is "one part of the business". Repeats are one row.
- **Tests:** `test_statement_kinds_and_claims.py`, `test_concall_guidance_dedupe.py`.
- **Limits:** a language model reads the call first. The speaker's role is as it read it: the call gives Gaurav Lohia as COO, NSE's filing as executive director.

### F09 Data quality 77.8%
- **Where, shown:** p26.
- **Code:** `reporting/data_quality.py::detail`, `scoring.py::data_quality_checks`.
- **Root cause:** one percentage mixed missing fields, a short record and the source.
- **Correction:** separate answers for fields, years, freshness, source, industry framework and repeated figures. The formulas are printed. Whole numbers only.
- **Tests:** `test_consistency_and_data_quality.py`, `test_share_basis_and_falls.py`.

### F10 AI commentary missing
- **Where, shown:** p25, no reason given.
- **Code:** `llm/commentary.py`, `llm/client.py`, `orchestrator._run_ai_analysis`.
- **Root cause:** the free model sometimes returns text that is not valid JSON; the error was swallowed.
- **Correction:** a reason code, a limited number of tries, then the second model. With no answer the report is still made and says why. No commentary is made up.
- **Tests:** `test_ai_commentary_failures.py`.

### F11 AI claims without evidence
- **Code:** `llm/ai_evidence.py`, `llm/ai_schema.py`.
- **Correction:** every figure must be in what the model was given, under its own name and period. Also taken out: inquiries as orders, capacity as guidance, moat, undervalued or "attractive" from a low multiple, a margin of safety from a multiple, lasting growth from few years, net cash as debt. What would prove a good reading wrong may not be an improvement. Lines are marked fact, reading or not certain.
- **Tests:** `test_ai_evidence.py`, `test_statement_kinds_and_claims.py`.
- **Limits:** the checks are rules on words, so a new way of saying an unsupported thing can pass. A paragraph can end up empty when its only sentence fails.

### F12 No check across the report
- **Code:** `reporting/consistency.py`, run in the pipeline's report check and before every PDF.
- **Correction:** each repeated figure is compared by value, unit, period, basis, source and formula. The result is kept as data and printed on the last page.
- **Tests:** `test_consistency_and_data_quality.py`.

## The four figures the company publishes

### F13 Exports, largest customer, spares, quarter margin
- **Root cause:** nothing read them from the filings.
- **Correction:** `bie/stated_figures.py` reads them with page and quote: exports 42% of FY26 sales, largest customer 2.1%, spares and service ₹54 Cr in Q2, Q2 margin 19.4% against 20.7%. The contingent liabilities note and the auditor's list of group companies are read too.
- **Tests:** `test_stated_figures.py`.
- **Limits:** they appear after a company's deep report is built again.

### F14 Quarter margin 19% beside the company's 19.4%
- **Root cause:** Screener prints a whole number.
- **Correction:** `growth.exact_margin` works out one decimal where sales are ₹200 Cr or more and it agrees with Screener's. Tests: `test_stated_figures.py`.

## Found while looking at every page

| ID | Shown | Root cause | Correction and test |
|---|---|---|---|
| F15 | Half of the year's cash called strong with no note | ₹156 Cr of Lohia's ₹325 Cr came from other dues going up | Said on the page: `fcf.other_dues_in_cash`; `test_cash_and_capital_records.py` |
| F16 | "Insufficient data" for quarterly margins of every company | A rule for yearly figures was applied to two four-quarter averages. This came from the earlier round of this work and was never committed | `margin_trend._year_on_year`; `test_quarterly_intelligence.py` |
| F17 | Ownership table missing | Dates are stored as text and a new mark read them as dates. Also from this work, never committed | `research_context._quarters`; `test_ownership_quarters.py` |
| F18 | Ownership change "over a year" that was nine months | The fifth row back was taken; 129 filings fall between quarter ends | Looked up by date; same test file |
| F19 | HDFC Bank: "share count rose 101%, dilution" | Its bonus of August 2025 was read as new shares. Bajaj Finance the same | Book value on today's shares; the rise is 1.0%. `test_share_basis_and_falls.py` |
| F20 | Past P/B half or a fifth of the true one after a bonus or split | An adjusted price was divided by an unadjusted book value | `historical_valuation.past_years`: HDFC Bank FY25 1.34x to 2.68x, Bajaj Finance 1.13x to 5.73x. Same test file |
| F21 | "Fell 2.64 points in one quarter" for a fall over a year | Old stored rows were printed | Worked out from Screener's consecutive quarters. Same test file |
| F23 | 12 years on file called "a short record" | Only the years saved with the old report were counted | Says how many are on file now. Same test file |
| F24 | Empty ROCE chart for banks; P/E legend with no P/E; "Middle"; "Net deleveraging"; titles cut from their cards | Page wording and layout | `EditorialReport.tsx`, `ResearchCards.tsx`, `words.ts` |

### F22 A bank's cash flow score (fixed)
- **Was:** the part had no measure, stood at 50, and a test made for industrial companies then moved it (HDFC Bank: 43.8, at 6% of the score).
- **Now (user, 26 December 2026: "no need of cashflow for banks"):** left out, its share goes to the other parts, and the score section says so.
  `scoring.NOT_SCORED`, read by the full score, the second look, the quick score and the framework's Fundamental score.
- **Effect:** HDFC Bank 67.5 to 68.6 with all of today's rules (69.0 from this change alone). Seen after its next run.
- **Other lenders and insurers (user, 26 December 2026: yes):** the same. Their net margin stood in this place, though it already counts under
  profitability, and the industrial test moved it. Seen after each company's next run.

## Effect on scores

All 52 saved companies were worked out again, read only, against the code as it stood when report 145 was made. The new core profit share (F01)
lowers 16 of them by 0.8 to 2.1 points, because other income is a real part of their profit: VADILENT −2.1, SHREECEM −1.9, WABAG −1.9, GNFC −1.8,
SYNCOMF −1.8, GRSE −1.5, METROBRAND −1.4, ANTHEM −1.3, SIGMA −1.1, and ACE, ADANIPORTS, AJAXENGG, BLS, FORCEMOT, SIKA, WELCORP by 0.8 to 0.9.
INDRAMEDCO and NAM-INDIA fall by 0.5. The rest move by 0.1 at most. Lohia stays at 80.4.

## What is still missing, and what would supply it

| Missing | Needed |
|---|---|
| Three-year growth, trends and steadiness for Lohia | Two more years of group accounts |
| Its deep valuation | A full-year results filing with NSE |
| 200-day average and weekly, monthly trends | More trading days since the listing of July 2026 |
| Loans to related parties, when loans fall due | Those notes of the annual report, which the app does not read |
| New parts in saved reports | A re-run of each report |

## Known test failure

`tests/technical/tradingview_screener/test_screeners.py::test_bond_returns_data` failed before this work and still does.

## The three readings, worked out another way (26 December 2026)

Every step was written again from the stored prices, results and shareholding, without the app's own code, and compared for all 2,624 stocks.
Six stored prices were also compared with NSE's own service (Lohia, HDFC Bank, Tanla, Nifty 50): all equal.

| Reading | Result |
|---|---|
| Relative strength | Returns equal for 2,669 of 2,669 stocks with a price. Lohia, Tanla and HDFC Bank equal; 110 of 2,590 stored readings differ slightly, because listings added on 25 December joined their peers after the last run |
| CANSLIM | All letters equal to a fresh run of the app. 252 stored totals are out of date: results were read, the consolidated rule applied and listings added after the last run |
| Combined | 2,623 of 2,624 equal. Lohia: 60.8 stored, 63.5 from the scores beside it |

Faults found and fixed, for every company:
1. **An old total beside new scores.** Combined and CANSLIM were only worked out by the daily job, so a report after a full analysis printed the
   reading from before it. Both are now refreshed by the analysis; the report and the one-stock view never show a total older than its parts (the Combined Score page shows the stored one); the report's kept cards
   are named by the latest scores (they were kept six hours).
2. **Stocks that stopped trading were still rated.** 21 had a strength from an old price against today's market (one read 93). No trade in ten
   days now means no strength, no N and S, and no Combined number. Ten or so of them are companies NSE renamed.
3. **Missing parts were not named.** The report now says, for example, "letters CIM at 70+; not measured: A, L" and "Watchlist, medium confidence;
   not measured: reward against risk". The strength is described as against the market, the sector and the peers, not the market alone.

Not checked: whether these readings predict anything; and the quality, technical and valuation scores inside Combined were taken as stored.
Tests: `tests/fundamental/test_readings_checked.py`.

## AI commentary and page breaks, after the user's review of FA-2026-000146 (26 December 2026)

| Point | Cause | Now, for every company |
|---|---|---|
| "30-35% revenue increase in the recycling segment" | Management said ₹30-35 crore; another statement held 30-35% | A part-of-business figure must have the unit management used. A company figure given to one part of the business is also removed |
| "Top percentile for profitability and efficiency" | The model was given percentiles | It is given places ("3rd of 7"). A ranking word stays only when the measure in its clause has that place; efficiency is not compared with peers |
| 101.2% and 101.3% | The report rounded twice (101.246 to 101.25 to 101.3); the AI's 101.2% was right | One figure, 101.2% |
| "Debt trend is net cash" | A label was given to the model as a trend | It is given the net cash in ₹ Cr |
| 99.58 beside 99.6 | The model had unrounded figures | It gets the figures as the report prints them |
| P/E passing 99.58 as a warning | No rule on distance | A level more than twice or under half of today's figure, or already passed, is removed |
| Banks | They were given cash flow and debt/equity, and what was written of them was removed again | They are not given them |

Two rules that removed true sentences were corrected ("grown at 10% over three years" was read as a comparison; plant capacity was judged by
the whole sentence). A saved commentary goes through the rules on units, places and levels when its report is opened; the stored text is unchanged.
Over the 52 saved commentaries: four lines removed, all in FA-2026-000146.

Page breaks: "Investing & financing" is one line at the head of section 07; the note on Growth stands in section 08's own table block; a table
of up to ten rows stays whole with its notes.

Limits: the model's words differ each time, and the rules catch the kinds of mistake they were written for, not every one. A warning level at
today's own figure still passes.
