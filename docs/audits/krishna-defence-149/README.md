# Krishna Defence, FA-2026-000149: layout follow-up

Done on 26 December 2026 from `Krishna_Defence_149_Claude_Followup.md`, for the report of every company.
**Switched on since 27 December 2026**, on the local branch `fno` only: not pushed, not deployed. The layout work changed no figure, score, AI
instruction or stored row. The figures and words were corrected after it, as a separate step: see "The accuracy release" below.

| File here | What it is |
|---|---|
| `FA-2026-000149-revised.pdf` | the same report in the new layout, 34 pages (was 36) |
| `before-and-after.pdf`, `sample-*.png` | old and new pages side by side: score pages, business and deals, management's words, closing pages |
| `CONTENT_ISSUES.md` | the figures and words that do not fit together, each with its cause. **All are settled** |

The original, `backend/reports/FA-2026-000149.pdf`, is untouched (SHA-256 `8d06e68a…a937a4`). Both versions were drawn from one saved copy of the
data (SHA-256 `959423e9…f7d889`).

## Page map
Percent = how far down the page is used.

| Part | Before | After | What changed |
|---|---|---|---|
| 01 Cover and summary | 1–2 | 1–2 | |
| 02 Business and operations | 3–4 | 3–4 | |
| 03 Quarterly momentum | 4–5 | 4–5 | |
| 04 Financial trajectory | 6–7 | 6–7 | |
| 05 P&L quality | 7–9 | 7–9 | M1 to M5 stand apart from their explanations |
| 06 Balance sheet | 9–11 | 9–11 | the date cut in two on page 10 is whole |
| 07 Cash flow | 11–12 | 11–12 | |
| 08 How the score is made | 13–16 | 13–16 | the part's name and score repeat when its table goes on over a page |
| 09 Scoring and multiples | 17 (51%), 18 (47%) | **17 (98%)** | two half pages made into one |
| 10 Valuation lenses | 19–20 | 18–19 | price ranges stay on one line; the price mark is easier to see |
| 11 Peer benchmark | 20–22 | 19–21 | chart labels stand nearer their points; clearer lines to the others |
| 12 Business, deals and management | 23–26 | **22–24** | page 24's empty half is gone: figures in two halves, deals across the page |
| 13 Industry, market and technical | 26–28 | 25–27 | dates in their own column; the return table keeps to its column |
| 14 Risks and scenarios | 29–30 | 27–28 | catalysts together; "What to monitor" in pairs |
| 15 Concalls and guidance | 30–32 | **29–30** | opens on its own page; the quotes table is on one page |
| 16 News and analyst view | 32 | 31 | |
| 17 AI analysis | 33–34 | 31–33 | |
| 18 Methodology and sources | 35, 36 (38%) | **33, 34 (79%)** | the nearly empty last page is gone |

New on every report: 18 bookmarks (19 for lenders), one for each section, and the section's name in the middle of the foot on a page that begins inside a section.

## Checks
| Check | Result |
|---|---|
| Content, old layout against new, 52 saved reports | 52 of 52 the same: each heading, row, figure, source, quote and chart value, in order, on the page and in the PDF |
| Content, 24 made-up copies (Krishna Defence, Lohia, HDFC Bank) | 24 of 24 the same |
| Layout, 52 reports and 24 copies | no fault |
| Bookmarks and page counts | all at the right section; every foot right |
| Krishna Defence, all 34 pages | looked at one by one, at readable size |
| Lohia, all 29 pages | looked at in grey, small |
| Backend tests | 4,369 run; one failure left: `test_export_template_is_not_older_than_frontend_source`, which said the new layout was not switched on yet; it passes now |
| TypeScript | no errors |

The made-up copies: no data, one acquisition, 5 and 15 announcements, a 110-letter company name, 6 and 12 peers, no AI commentary.
They found two faults that were then corrected: the long name pushed the cover onto a second page, and wrapped in the page head.
A second failure in the full run was a fault in a new test; it was corrected and that file run again (17 passed).

The layout check looks for: small text, text outside the margins, text over text, a heading alone at the foot, a date or sign cut in two, an empty
half page beside a full one, nearly empty pages, wrong bookmarks, wrong page counts.

### Not checked
- Printing on paper, and reading in Acrobat or other programs: only Chromium's PDF was read, by three tools.
- The other 50 companies were checked by the tools, and only in part by eye.
- With 12 peers the report shows 8, as before.
- NSE was not asked again about the two prices. The call reader's raw answer is not stored, so why "crores" was lost is not known.

## Files changed
| File | What |
|---|---|
| `frontend/src/pages/full-analysis/EditorialReport.tsx` | what stands together, cover name size |
| `frontend/src/pages/full-analysis/report/styles.ts`, `parts.tsx` | the print rules |
| `frontend/src/pages/full-analysis/research/ResearchCards.tsx` | acquisitions, dated lists, price ranges |
| `frontend/src/shared/components/metrics/ScoreExplained.tsx` | score tables that repeat their name |
| `frontend/src/shared/charts/PeerScatterChart.tsx` | label places, on paper only |
| `backend/app/reporting/pdf_outline.py` (new), `editorial_pdf_service.py` | bookmarks and feet; if they fail the PDF goes out without them |
| `backend/scripts/report_ui/parity.py`, `layout.py`, `stress.py` (new) | the checks |
| `backend/tests/reporting/test_pdf_outline.py` (new) | 17 tests |

## The accuracy release, 27 December 2026
From `Claude_Report_Accuracy_and_Release.md`, for the report of every company. Each issue, its fix and its test: `CONTENT_ISSUES.md`, "Outcome".

| Phase | What was done | Where |
|---|---|---|
| 1 Layout | made the default; the layout before it is kept | `backend/app/reporting/html_export_service.py` |
| 2 Time of the report | the saved time of the analysis is printed, not the drawing computer's clock | the page, `EditorialReport.tsx` |
| 3 Figures | NSE's official close; one P/E basis for peers; amounts as said on the call; cash conversion named rightly | `prices/official_close.py`, `reporting/against_close.py`, `bie/valuation.py`, `interpretation/said_amounts.py` |
| 4 Cross-check | one count, from the page as printed | `reporting/consistency.py` |
| 5 Commentary | the app writes the sentences from its own figures; a model only chooses among them and may add a short reading; every reading is checked for measure, direction, period and meaning, and dropped if one of them is wrong | `reporting/facts.py`, `llm/narrative.py`, `llm/claims.py` |
| 6 Tests | see below | `backend/tests/` |
| 7 The 52 reports | corrected copies beside the originals | `backend/scripts/report_ui/revise_reports.py`, `reporting/revise.py` |

### Krishna Defence, before and after
The corrected copy is `FA-2026-000149-corrected.pdf` here (36 pages).

| | Before | After |
|---|---|---|
| Overall score | 80.7 | 80.7 |
| Price | last trade, and the close in other places | ₹1,496.50, NSE's official close, −3.03% |
| Peers' P/E: Garden Reach, Bharat Dynamics | one figure in the table, another in the valuation | 30.16x and 84.05x in both |
| Peer multiple; value from peers; blend | 39.9x; ₹1,144; ₹487 | 38.5x; ₹1,103; ₹475 |
| The three multiples | direction written by the model | "All three displayed multiples are below their respective peer benchmarks." |
| Guidance | "₹400–450", the crores lost | "₹400–450 Cr", period not said |
| Waveoptix growth | read as the group's | named as the associate company's own |
| Cash conversion, 156.4% | wrong denominator named | same figure, "profit before working-capital changes" |
| Cross-check | 22 of 22 on one page, 26 on another | 23 of 23 on both |
| Time on the last page | 09:34 pm, then 02:00 pm | 09:32 pm IST, as saved |

### The 52 reports
All 52 are complete: 44 in the first run (27 minutes) and the last 8 as the free models' daily limit allowed. Only free models were used, and nothing in the database or the saved originals changed.

| | |
|---|---|
| Overall score the same as in the original | 52 of 52 |
| Sentences written by the app from its own figures | 2,340 (1,875 chosen and ordered by a model, 465 by rule) |
| Short readings written by a model and passed by every check | 117; all were read, and each says only what rose or fell and what is above or below peers |
| Reports whose repeated figures all agree | 50; the other two are under Open |
| Reports without a layout fault | 50; the other two are under Open |

### Tests
Whole backend suite on the final code, with the new Elliott Wave rules merged in: 4,579 run, 5 skipped, 3 failures, none in the report:
`test_the_session_table_follows_its_formulas` (stored prices rounded differently), and two Elliott reference charts, HDFCBANK weekly and ITC monthly,
which fail on the Elliott branch by itself too. TypeScript: no errors. Made-up copies: 24 of 24 without a layout fault.

### Switch, and back
| To | Do |
|---|---|
| Print the layout from before | `REPORT_LAYOUT=previous` in `backend/.env`, restart the backend. The corrected figures stay |
| Undo the release | `git revert` the report commits after `ec4909d` (`git log ec4909d..fno --oneline`). Nothing in the database was changed, so nothing needs restoring |
| Drop the corrected copies | delete `backend/reports/revisions/`; the originals are not in it |

After a change under `frontend/src`: `npm run build:export` in `frontend/`.

### Open
- Vadilal Enterprises (096) and GPT Healthcare (113) each hold one true mismatch from their own old run. The report says so; a new analysis is needed.
- Report 077, page 4 holds little (a note by itself), as it did before.
- Report 091 (Pine Labs), page 1: one minus sign ends a line and its ₹ amount starts the next. The figure is right.
- A corrected copy is made from what its analysis saved. A figure that was never saved is said to be missing, not looked up again.
