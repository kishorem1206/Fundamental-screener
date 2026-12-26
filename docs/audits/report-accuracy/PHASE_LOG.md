# Report accuracy: phase log

Work on `docs/analysis/claude_code_financial_research_master_prompt.md`, 26 December 2026. Decisions by the user are in its section 0.
Earlier work that was checked and not repeated: `docs/audits/full-analysis-validation/` (36 industries) and commit `07d3ff4`.

## The six faults

| Fault | Rule now | Where |
|---|---|---|
| "3-year" and "5-year" averages from fewer years | All the years in the name, or no figure | `engine.average_of_last` |
| Trends from two years | Three years at least, else "too few years" | `engine.trend_direction`, `diagnostics.margin_stability_score` |
| Days figures from two sets | Receivable, inventory, payable days and the cycle from one set, Screener's first | `screener_metrics_override._apply_days` |
| Net debt on two methods in one series | A year whose current investments are not known is left blank when another year counts them | `screener_statements.net_debt_unknown` |
| AI wording | Claims with no figure behind them are taken out, quoted scores corrected, conviction low under three years | `llm/ai_schema.check_claims` |
| Every management remark called guidance | Each has a kind; only what the company calls guidance is guidance | `interpretation/guidance_sense.kind_for` |

## Also changed

- Score explained: `calculations/score_breakdown.py`, tables in `scoring.py`, `ScoreExplained.tsx`. No threshold or weight was changed; the
  table form gave the same score as the old code for 60,000 made-up companies.
- Working capital days and cash conversion cycle side by side: `working_capital.compare_measures`, `WorkingCapitalMeasures.tsx`.
- Quarter on quarter only against the quarter right before; four-quarter blocks only over an unbroken run (`quarterly_intelligence/growth.py`).
- "nY" change and CAGR only when the whole window is on file (`historical_trends.py`).
- Past P/E and P/B are blank when their price is from after the year end (`historical_valuation.past_years`, the only reader).
- Saved reports lose short averages and trends, and get the AI wording check, when opened. The stored row is not changed.
- Directors who left after the governance filing are marked. Rules not met are listed apart from rules met. Sector flags say what is, not what will be.

## Effect on scores

All 52 saved companies worked out again, read only, with the last commit's code and with this working tree: 5 differ. Lohia Corp 81.5 to 80.4,
Nestle 79.5 to 82.2, Glottis 62.2 to 55.4 (mainly the consolidated-only rule: one year of group accounts), HDFC AMC 82.8 to 83.2, Siemens Energy 78.4 to 78.3.
Against the scores stored in the reports, 14 move by more than 2 points, also with the last commit's code: newer figures and changes made before this work.

## Left as it is

- A bank's cash flow part: left out since the user's decision of 26 December 2026 (F22). Other lenders keep the net margin in its place, still moved by a test made for
  industrial companies: the user's choice
- Nestle's yearly growth is not scored: three years of group accounts, one of them 15 months.
- `test_bond_returns_data` fails, as it did before this work.

## Third round: audit of report FA-2026-000145

Finding by finding in `POST_IMPLEMENTATION_AUDIT.md` (24 findings, all fixed; the last part checks relative strength, CANSLIM and Combined another way). Scores move by at most
2.1 points; the list is there.

## The report's look (user's design, 26 December 2026)

| Asked for | Done |
|---|---|
| Cover | One dark green band from edge to edge with the score ring; rating, six figures without boxes, summary; a page of its own |
| Sector key metrics | R and B marks with their meaning below; a POOR row is pink; status as a coloured word on one line |
| Score | A bar for each part (green from 65, the app's own line for good), dark band for the total, dashed box for what is not measured. The Scores tab has the same |
| Cut borders | The sheet has no side margin; the report keeps 12 mm of its own (`editorial_pdf_service._MARGIN`, `@media print`) |
| Page breaks | Rows, charts and small cards stay whole; table heads repeat |
| Charts | Printed at their own size (a print rule had shrunk them, words included); larger words; peer names never on a bubble or outside the drawing |
| Fewer boxes | A card is a heading and its content under a thin rule. Boxes are left for notes, warnings and the good and bad cases |

The heading font is in the file (`frontend/src/assets/fonts/`, SIL Open Font License): from the web it came too late for two of four PDFs.

## Report redesign, 26 December 2026
Presentation only; see `docs/audits/report-redesign/README.md`.
