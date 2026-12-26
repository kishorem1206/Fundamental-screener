# Premium PDF redesign: progress

Specification: `claude_code_premium_pdf_ui_redesign.md` (project root). Work of 26 December 2026, branch `fno`. Layout only: no figure, score, heading, sentence or source was changed, and no AI call was made.

**State: phases 01 to 20 done, and switched on on 26 December 2026 with the user's yes.** The app downloads the new design. Lohia, printed by the app's own PDF code after the switch: 30 pages, the same content, no layout fault.

## Result
| | Lohia (LCL) | HDFC Bank | Tanla | All 52 saved reports |
|---|---|---|---|---|
| Pages, before and after | 25 → 30 | 26 → 29 | 27 → 32 | 23–33 → 27–38 |
| Text and figures, compared | same | same | same | 52 of 52 the same |
| Charts, data compared | 11, same | 9, same | 12, same | same |
| Layout faults found by the checker | 0 | 0 | 0 | 0 |
| Smallest text, before and after | 7.5 → 8 pt | → 8 pt | → 8 pt | nothing under 7.9 pt |

Reports are longer because small text is larger, margins are 16 mm and cards, tables and charts are no longer cut.

Files, in `docs/audits/report-redesign/` (PDFs stay on this computer, not in git): `premium-LCL.pdf` beside `premium-LCL-baseline.pdf`, and the same for HDFCBANK and TANLA; `premium-*-contact-sheet.png` shows all pages at a glance.

## The baseline
- The frozen baseline is report FA-2026-000146 after its AI commentary and page breaks were corrected earlier the same day: 25 pages, A4, SHA-256 starting `8acf963f2bd85994`.
- The copy attached to the request (26 pages, SHA-256 starting `d9c777882e2404dc`) is older. It differs from the baseline by: the page count in the footer; "Investing & financing" standing in another place; "other loans given" now "loans given"; cash conversion 101.3%, now 101.2%, as elsewhere in the report. These come from the earlier correction, not from this redesign.
- Baseline fonts: Inter and Source Serif 4, with Georgia, San Francisco and Lucida Grande for a few signs. Georgia is gone now: ₹ in headings comes from Inter. The signs → ● ★ ✓ still come from the Mac's own fonts.
- 52 saved reports were frozen with their data and a fixed clock, then drawn with the old and the new design. Three of them (LCL, HDFCBANK, TANLA) are kept as test data in `backend/tests/fixtures/report_ui/`.

## Phases
| Phase | Done | Main files |
|---|---|---|
| 01 Baseline | Renderer traced; 52 reports frozen; old PDFs kept | `backend/scripts/report_ui/parity.py` (`freeze`) |
| 02 Content parity | Every text block, figure, heading, row and order, and every chart's data, compared; the PDF is read back too. 17 tests, most of which plant a change and expect it to be found | `parity.py`, `backend/tests/reporting/test_report_ui_parity.py` |
| 03 Design rules | Colours, type sizes in points, spacing in one place | `frontend/src/pages/full-analysis/report/design.ts`, `styles.ts` |
| 04 Shell, cover, header, footer | Green cover with score ring, company name on every page, page X / Y | `styles.ts`, `EditorialReport.tsx` |
| 05 Section hierarchy | Large gold number, rule, eyebrow, title; cards only for charts and callouts | `styles.ts`, `parts.tsx` |
| 06 Tables | One style, right-aligned figures, repeated heads, own company marked | `styles.ts` |
| 07 Charts | Dash patterns and markers besides colour, zero lines, names placed clear of each other; same data | `TrendChart.tsx`, `frontend/src/shared/charts/` (6 files) |
| 08 Summary, operations | Key figures in a ruled grid; alerts and notes separate from results | `EditorialReport.tsx`, `parts.tsx` |
| 09 Quarters, history | Charts full width; short histories share a card with their notes | `EditorialReport.tsx`, `TrendChart.tsx` |
| 10 P&L, balance sheet, cash flow | Facts in two columns, flags with their evidence | `styles.ts`, `FigureNotes.tsx` |
| 11 Scoring detail | Fixed columns; the rule under each measure; a group stays with its rows | `ScoreExplained.tsx`, `styles.ts` |
| 12 Valuation, peers | Bars against the price, scatter labels, peer tables | `PeerScatterChart.tsx`, `ResearchCards.tsx` |
| 13 Business, governance, industry | Value chain by length of text; dated lists | `ResearchCards.tsx` |
| 14 Risk, guidance | Register layout; management's words in italics with speaker | `EditorialReport.tsx` |
| 15 News, AI | AI section in its own red-brown; removed sentences stated first | `EditorialReport.tsx`, `styles.ts` |
| 16 Methodology | Key of tags, sources, how far the figures can be relied on, cross-check | `EditorialReport.tsx` |
| 17 Page breaks | No heading alone, no split card, no amount or date cut by a line's end | `styles.ts`, `parts.tsx` (`Amounts`, `keep`) |
| 18 Stress test | 52 reports and 5 awkward copies, see below | `backend/scripts/report_ui/layout.py` |
| 19 Looking and accessibility | See below | |
| 20 Final checks | See below; switched on | |

## Phase 18: what was tried
- 52 saved reports in 13 NSE sectors and about 20 of the app's industry frameworks, among them a bank, lenders, an asset manager, fintech, IT, hospitals, cement, ports, defence, consumer and loss-making or newly listed companies. **Industries with no saved report were not tried**; no new analysis was run for this.
- Five altered copies of one report: no history, one year, two years, losses with zeros and gaps, very long names. All five: same content, no layout fault.

## Phase 19: what was looked at
- Every page of Lohia, HDFC Bank and Tanla (91 pages), rendered at about 90 DPI rather than the 120 to 150 the specification asks for; every page that changed after that was looked at again. The accessibility review looked at 130 DPI.
- Contact sheets of ten more: SUZLON, GROWW, GNFC, ADANIPORTS, KMCSHIL, MAXHEALTH, MUTHOOTFIN, HDFCAMC, PINELABS, GLOTTIS. **The other 39 were checked by the two programs, with only single pages looked at.**
- Six pages in grey and three in colour at 130 DPI: lines, bars and statuses can be told apart without colour.
- Four read-only reviews (design, accessibility, page breaks, content). Their faults are fixed except those listed next.

## Accepted, not changed
- About twelve reports have a half-empty page before "Business, deals & management", where the next card does not fit whole.
- The relative price chart does not start at zero: it compares lines that all start at 100.
- Charts leave out years without a figure and join the years around them (Jeena Sikho: ROCE FY2023 to FY2026, no FY24 in sales). The data was not touched; the table beside the ROCE chart shows the gaps.
- With no price history at all, the relative price chart is an empty frame (seen only in the altered copy).

## Seen in the content, left as they are
The specification says to record these, not to fix them.
- Texts cut short where they are stored: value chain ("and c…"), some NSE announcements ("Kopri Bio Engineeri", "approved the pro").
- Raw link marks (`{# https://… #}`) inside Screener's summary of Shree Cement.
- "5 quarter(s) on record" over a table of six quarters (Lohia).
- Suzlon's order book ÷ revenue prints 0.00x, which looks like a missing figure stored as zero.
- Older saved reports say that they hold older figures; a new analysis removes that.

## Final checks
| Check | Result |
|---|---|
| Content, 52 reports, page and PDF | 52 of 52 the same |
| Content, 5 altered copies | 5 of 5 the same |
| Layout, 57 PDFs | 0 faults |
| Parity tests on the new build | 17 passed |
| Backend tests, after the switch | 4,347 run, 1 failure: `test_bond_returns_data` (known before) |
| Claude Code hooks tests | 25 passed |
| TypeScript | no errors |
| The app's other 18 tabs, before and after (Tanla light and dark, HDFC Bank and Lohia light) | Nothing changed. Some pictures differed in one run and not in the next: drawing time |

The checks themselves were made stricter on the way: every figure must be in the PDF as often as on the page, and a sign, ₹ or date cut in two is a fault. Planted faults were found.

## Run them again
```bash
cd frontend && npx vite build --config vite.export.config.ts        # builds to dist-export only
cd backend && uv run python -m scripts.report_ui.parity compare OLD_TEMPLATE ../frontend/dist-export/export.html PAYLOAD.json --pdf OUT
cd backend && uv run python -m scripts.report_ui.layout OUT/*.pdf --fill
cd backend && REPORT_UI_TEMPLATE=../frontend/dist-export/export.html uv run pytest tests/reporting/test_report_ui_parity.py -q
```

## Switch on, and back
On: copy `frontend/dist-export/export.html` over `backend/app/reporting/templates/export_dashboard_template.html` (`npm run build:export` in `frontend/` builds and copies). Back: restore that file from the commit before the redesign. Saved reports take the look of the template in use the next time they are downloaded.

## Follow-up, 26 Dec 2026: Krishna Defence review
Page breaks, bookmarks and section names in the foot for every company; content the same in 52 of 52. **Switched on 27 December 2026** (local branch `fno`, not pushed); `REPORT_LAYOUT=previous` in `backend/.env` goes back.
Page map, samples and checks: `docs/audits/krishna-defence-149/README.md`; figures that did not fit together, and how each was settled: `CONTENT_ISSUES.md` beside it.
