# Krishna Defence, FA-2026-000149: layout follow-up

Done on 26 December 2026 from `Krishna_Defence_149_Claude_Followup.md`, for the report of every company.
**Not switched on:** the app still prints the design from before. No figure, score, AI instruction or stored row was changed.

| File here | What it is |
|---|---|
| `FA-2026-000149-revised.pdf` | the same report in the new layout, 34 pages (was 36) |
| `before-and-after.pdf`, `sample-*.png` | old and new pages side by side: score pages, business and deals, management's words, closing pages |
| `CONTENT_ISSUES.md` | the figures and words that do not fit together, each with its cause. **All are still open** |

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
| Backend tests | 4,369 run; one failure left: `test_export_template_is_not_older_than_frontend_source`, which says the new layout is not switched on |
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

## Switch on, and back
On: `npm run build:export` in `frontend/`. It builds and puts the new template in place. Back: restore
`backend/app/reporting/templates/export_dashboard_template.html` from git. Until it is switched on, run the two report test files with
`REPORT_UI_TEMPLATE=../frontend/dist-export/export.html`.
