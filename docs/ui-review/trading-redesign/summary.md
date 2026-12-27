# Trading redesign: summary

The Trading side has a new look and way of moving about. Figures, rules, sources, addresses and files are the same. Nothing is committed, pushed or deployed.

**See it:** http://localhost:5184 (bench, test data), or your own app at http://localhost:5174, which shows the working folder. Choose Trading at the top, then any page on the left.

## What was wrong, and what changed
| Before | Now |
|---|---|
| Tables, counters and tabs were cut at the edge | names and column heads stay in view; "More columns" shows there is more; tabs and counters move sideways or wrap |
| Coming back from a stock lost the list, the sort and the place | Back returns to the same row, order and scroll, on every page |
| Each page opened a stock in its own way | one view for a stock and an index, with the price and its date |
| Panels and menus covered the chart | the chart makes room; on a small screen they are sheets that close with Escape |
| A phone showed cut labels and floating buttons over the last row | one column, a bar of five, larger touch areas, nothing over the last row |
| The dates of data were hard to find | each page names its session; open weeks are marked provisional |
| Grey text was too pale | 4.5 to 1 contrast or better in both themes |

## Pictures, before and after
In `backend/reports/ui-review/` (kept out of git). For dark, `_dark` before `.png`.

| Page | Before | After | After, phone |
|---|---|---|---|
| Opportunities | `before/op__1440.png` | `after/op__1440.png` | `after/op__400.png` |
| RSI | `before/te_rsi__1440.png` | `after/te_rsi__1440.png` | `after/te_rsi__400.png` |
| Elliott Wave | `before/te_elliott__1440.png` | `after/te_elliott__1440.png` | `after/te_elliott__400.png` |
| Chart | `before/ch__1440.png` | `after/ch__1440.png` | `after/ch__400.png` |
| Setups | `before/su_kell_table__1440.png` | `after/su_kell_table__1440.png` | `after/su_kell_table__400.png` |
| Stage | `before/st__1440.png` | `after/st__1440.png` | `after/st__400.png` |
| Trendline | `before/tl__1440.png` | `after/tl__1440.png` | `after/tl__400.png` |
| Daily | `before/da_movers__1440.png` | `after/da_movers__1440.png` | `after/da_movers__400.png` |
| Structure | `before/ms__1440.png` | `after/ms__1440.png` | `after/ms__400.png` |

## Read on
- [coverage.md](coverage.md): each of the 30 phases, with its pages, checks and what remains
- [final-checks.md](final-checks.md): the test results, and what was not tested
- [findings.md](findings.md): faults in data or rules, left as they are
- [decisions.md](decisions.md): how it is built

## Going back
`zsh docs/ui-review/trading-redesign/undo.sh` from the project folder takes out this work and nothing else. It first saves the redesign beside the pictures. The Named setups change in
`OpportunitiesPage.tsx`, the bond data fix and the reports stay. It was tried on a copy of the project, not here.

## Files
89 changed, 17 new (one of them the folder of checks, `backend/scripts/trading_ui/`). Most of the look is in `frontend/src/daylight/trading.css`. The full list is in [undo.sh](undo.sh).
