# Trading redesign: final checks

Run on 27 Dec 2026, on the final code, on the bench with a test user, recorded answers and a fixed clock.

| Check | Result |
|---|---|
| Every view, 1440 and 400 px, light and dark | 624 opened, 0 failed, 0 console errors |
| Same words, figures, columns, stocks and order as before, 1440 px | 155 of 155 views |
| The same, 400 px | 147 of 148. The one: the AI range panel now has its dates filled when it opens on a phone, as on a desktop, and so reads the facts for them (`GET`, no model) |
| Would it notice? Two cells swapped, two rows swapped, a row lost | caught in 112 of 112 and 110 of 110 views, each kind |
| Investing, Portfolio (test user), Macro, 24 pictures | the same as before; in 5 of them up to 18 pixels differ by a shade too faint to see |
| F&O, 24 pages, 1440 px light and dark, 400 px light | 72 of 72 the same words and pixels. All data calls were blocked, so the pages show their empty state, not live figures |
| A report's own file, drawn from the redesigned source against the committed one, 3 reports | same words, same pixels |
| Journeys, with the nine asked for, at 1440 and 400 px | all passed |
| All 46 Opportunities lists | each opens under its own name, with the stocks its button says; 5 are empty and say so |
| Ten window sizes: 320, 360, 390, 430, 844 × 390, 768, 1024, 1280, 1920, and 720 × 450 (200 % zoom) | nothing wider than the window, nothing over a control, last control clear of the bar |
| Theme changed with a row in focus, a table moved sideways, a menu open, a line drawn | place, focus and drawing kept, no request |
| Keyboard | tab rows, rows, menus and Escape; each stop named and shown |
| Slow and failed answers, nine pages | said in words; no broken values |
| A chart panel opened and closed ten times | no listener, canvas or element left behind |
| Files to download | 9 of 9 the same, byte for byte (for Stage and Trendline, the address asked for) |
| TypeScript, production build | no errors |
| `npm run test:drawings`, `npm run test:views` | 207 and 9 passed |
| Browser drawing cases | 46 cases: 43 pass, 3 fail (E15, E17, E29), as before this work. See the note below |

## Speed and size
| | Before | Now |
|---|---|---|
| First rows or chart, nine pages (test server, median of 5) | 0.48 to 0.63 s | 0.51 to 0.65 s, about 5 % more |
| Requests on opening, nine pages | 29 to 65 | the same on each page |
| Main script, compressed | 669 kB | 697 kB |
| Main styles, compressed | 28 kB | 47 kB |

## Accessibility (axe-core 4.10.2, 624 views)
No critical or serious fault is left in the app's own pages. Left, all "moderate": the running-analyses line lies outside every landmark (as before), side panels are landmarks inside the
page, Explain's own header and foot are read as the page's, and one heading in Quality skips a level.

## How the drawing cases were counted
The computer ran out of battery and slept for six hours in the middle of the full run. In that run E15, E17, E18, E19, E20, E25, E26, E29 and E45 failed. Run again on their own:
E18, E19, E20 and E45 pass. E25 and E26 failed again, because the user's weekly job was running and its window lay over the button they press; with that window made small, both pass.
After the full run two style rules were added for the chart's side panels. The 20 chart and panel views were opened again at both sizes and in both themes, with the same result as above.

## Added after the hand-over (27 Dec)
- `test_theme_tokens.py::test_every_token_a_page_reads_exists_in_dark` failed because of this work and was missing from the first report. The guard now knows `trading.css`, for that file alone, and a new
  test keeps its tokens inside it. The whole backend suite, run after it was found: 4,544 passed, 5 skipped, 4 other failures, all named below.
- The status line was opened on nine pages of the three sides at 1440 and 400 px: nothing of the page lies behind it.
- The full drawing suite with the line showing: E15, E17 and E29 failed as before, and E37 (dragging the favourites bar). The chart library's divider between price and volume lay above the bar
  wherever the two met, at any window height; the chart's own layers now stay below it, and E37 passes.
- While the weekly job kept the computer busy, E30 and E45 also failed on some tools ("still there" half a second after Delete). On a quiet computer E45 passes, and so do the 12 tools of E30 that had
  failed, with and without the divider change.

## Failing before this work too
- Drawing cases E15, E17 and E29 fail in the same way in the interface from before (run on the same port and data).
- `test_the_session_table_follows_its_formulas`, and `test_elliott_reference` for HDFCBANK-1W and ITC-1M.

## Fails because this work is not committed
- `tests/reporting/test_export_template_freshness.py::test_export_template_is_not_older_than_frontend_source` compares file dates. The report itself is unchanged (above). When the redesign
  is accepted: `npm run build:export` in `frontend/`.

## Not tested
- Live services: Kite, NSE and Yahoo prices during market hours, a live AI question, a real job, a sent alert, saving a value to the production database.
- A real phone or tablet, Safari and Firefox, a screen reader. Everything ran in Chromium.
- Inside the TradingView embed.
