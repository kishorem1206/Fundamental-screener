# Editorial report: redesign of 26 December 2026

Presentation only. No figure, score, heading or section order was changed; the few changed words are listed under Checks. No calculation was touched by this step.

## Look at it
- `LCL-before-and-after.pdf`, `HDFCBANK-before-and-after.pdf`, `TANLA-before-and-after.pdf`: contact sheet first, then every original page beside the new page or pages holding the same content.
- `*-contact-sheet.png`: the whole new report at a glance. `LCL-original.pdf`, `LCL-redesigned.pdf`: the two full reports.
- The PDFs stay on this computer (about 33 MB, not in git); the contact sheets and this note are in git.

## What was done, phase by phase
| Phase | Work | Files (under `frontend/src/` unless said) |
|---|---|---|
| 1. Design rules | Colours, type, spacing in one place; Inter and Source Serif 4 kept in the app (SIL Open Font License) | `pages/full-analysis/report/design.ts`, `report/styles.ts`, `assets/fonts/` |
| 2. Shared parts | Section head, tags, metric tiles, chart legend, price chart | `report/parts.tsx` |
| 3. Pages | Cover, 17 or 18 sections, risk and news lists, AI section, appendix | `EditorialReport.tsx`, `research/ResearchCards.tsx`, `shared/components/metrics/ScoreExplained.tsx` |
| 4. Charts | Colours, heights, straight lines; same data | `TrendChart.tsx`, `shared/charts/` Waterfall, RadarScore, RebasedPerformance, PeerScatter |
| 5. Page furniture | Ivory page, company name at the top, page number at the foot, set by the report itself | `report/styles.ts`, `backend/app/reporting/editorial_pdf_service.py` |
| 6. Page breaks | No split card, lone heading, lone last row or overlapping header; long score table may run over | `report/styles.ts` |
| 7. Tests | Two tests taught the new place of the margins and colours; one added | `backend/tests/reporting/test_export_template_freshness.py`, `backend/tests/platform/test_theme_tokens.py` |

## Second pass, after the user's review of the Lohia PDF (26 December 2026)
| Point | Result |
|---|---|
| Lone heading of section 15 | Starts on page 20 with its content |
| "Data coverage" cut off (section 06) | Stays with the card before it |
| Small text | Text and tables 9 pt, notes about 8.2 pt, nothing under 7.5 pt |
| Radar figures on the line; two bubbles overlapping | Figures stand in the clearest gap; bubbles smaller with a light edge (their real figures are almost the same, so they still touch) |
| Two styles of tag | Letters (R, C, B) in every table with a key below it; written tags elsewhere |
| Double full stop | Gone |
| Last page nearly blank | Holds "This analysis", the cross-check and the disclaimer |
| 58.6 x 15.8% = 9.3, printed 9.2 | The note says points are rounded to add up to the total |

Also found: the first copies in this folder were made while the deep report could not be read, and wrongly said none had been built. The app now tries twice and says so if it fails (`backend/app/reporting/research_context.py`, test in `backend/tests/reporting/test_deep_report_retry.py`). All files here were made again with complete data.

## Checks
- Content: Lohia, HDFC Bank and Tanla printed from the same complete data in both designs, every piece of text compared in order. Differences: tag letters and their keys, the rounding note, the full stop, the dot after a section's number, and on Lohia "Topic / Sentiment" printed twice (one long table became two short ones). Some date marks under charts are other dates, since the charts are drawn at another size.
- App: six tabs of Tanla and HDFC Bank, light and dark: the same, except the rounding note on the Scores tab.
- Pages: Lohia 26 to 24, HDFC Bank 27 to 26, Tanla 30 to 27.
- The PDF made by the app's own service has the same text as the one checked.
- Tests: 4,280, one failure that was there before (`test_bond_returns_data`); two new ones pass.

## Known limits
- Some pages end with a quarter to 40% free, where the next chart or card did not fit whole.
- On a phone-width screen the smaller growth measures are narrow and scroll sideways, as before.
- Saved PDFs take the new look the next time they are downloaded.

## Third pass: the premium PDF specification (26 December 2026)
Work, checks and open points: `docs/pdf-ui-redesign-progress.md`. Files here: `premium-LCL.pdf`, `premium-HDFCBANK.pdf`, `premium-TANLA.pdf`, each with its `-baseline.pdf` and contact sheet.
