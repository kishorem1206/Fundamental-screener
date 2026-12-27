# Trading redesign: coverage

Brief: `Claude_Trading_UI_Master_Prompt.md` (30 phases, user, 27 Dec 2026). Reference: [Trading_pages_2026-12-27.pdf](../Trading_pages_2026-12-27.pdf), 141 pages.
Not committed, not pushed, not deployed. All phases are done; [final-checks.md](final-checks.md) has the figures, [findings.md](findings.md) what was found and left.

"Verified" means the named check was run on the final code and passed. Desktop is 1440 × 900, phone 400 × 844. Data parity is `compare.py`: the same
answers given to both interfaces, compared by column name, stock and order. It shows the redesign kept the figures; it does not show the figures are right.

Pictures are `<id>__1440.png`, `<id>__400.png` and `<id>__1440_dark.png` in `backend/reports/ui-review/before/` and `after/` (kept out of git).

| Phase | Reference pages | Route and state | Change | Desktop | Phone | Dark | Data parity | Evidence | Remaining issue |
|---|---|---|---|---|---|---|---|---|---|
| 01 | all | every Trading route, tab, panel, menu, guide | 156 views listed with their address and clicks | n/a | n/a | n/a | n/a | -`views.py` | - |
| 02 | all | the interface before the change, port 5185 | frozen copy, pictures and recorded answers | n/a | n/a | n/a | recorded | -`before/`, `answers/` | Before pictures were taken in the light theme, and in dark for 20 views |
| 03 | 4, 6 | Opportunities → a list → a stock → back | one working slice of the new frame, table and stock view | verified | verified | verified | verified | op, op_detail; flow `opportunities` | - |
| 04 | all | colours, type, spacing, controls | one set of rules held to Trading (`trading.css`) | verified | verified | verified | verified | op, te_rsi; `audit.py` | - |
| 05 | all | menu, top bar, tabs, right column | 88 px menu, closable right column, sheets on small screens, Back steps | verified | verified | verified | verified | op, st, ms; flows, `widths` | - |
| 06 | all | counters, tabs, filters, search | counters wrap or move sideways, removable filter chips, zero counts can be chosen | verified | verified | verified | verified | te_rsi, st, tl; flow `indicators` | - |
| 07 | all | tables | names stay in view, the stock's column stays, More columns button, sort shown | verified | verified | verified | verified | te_macd, da_movers; `compare.py` | - |
| 08 | all | a stock or an index opened from a list | one kind of view, price with its date, Escape, focus back | verified | verified | verified | verified | op_detail, ms_index; `there_and_back` in every flow | - |
| 09 | 4–15 | Opportunities, overview and groups | group list with search, day's state in one card | verified | verified | verified | verified | op, op_g1 to op_g8; flow `opportunities` | - |
| 10 | 6–15 | Opportunities, all 46 lists | each opens under its own name with the stocks its button says | verified | verified | verified | verified | op_g1 to op_g8; flow `lists` | - |
| 11 | 16–19 | Technical → RSI, MACD | timeframes in one strip, chart then reading then every timeframe | verified | verified | verified | verified | te_rsi, te_rsi_d, te_macd, te_macd_d; flow `indicators` | - |
| 12 | 20–24 | Technical → Bollinger, Elliott Wave, TradingView | reading beside the chart; an empty main list explained; the embed sized to its place | verified | verified | verified | verified | te_bollinger, te_elliott, te_elliott_watch, te_tv; flows `elliott`, `tradingview` | The TradingView embed keeps its own look and is not checked for contrast |
| 13 | 25, 141 | Technical → Chart | toolbar in one row, two on a phone; Summary beside the chart or as a sheet | verified | verified | verified | verified | ch, ch_summary; flow `chart`, drawing cases | - |
| 14 | 26–34 | Chart → Financials, Business, Quality, Technicals, Seasonals | contents list, sticky heading, figures lined up | verified | verified | verified | verified | cs_financials, cs_business, cs_quality, cs_technicals, cs_seasonals; flow `stockpages` | - |
| 15 | 35–44 | Chart → News, Filings, Options, Volatility, Bonds, ETFs, Forecast, Community | the same frame; sources and dates by each figure | verified | verified | verified | verified | cs_news, cs_filings, cs_options, cs_volatility, cs_bonds, cs_etfs, cs_forecast, cs_community; flow `stockpages` | - |
| 16 | 45–54 | Chart, 18 side panels | one panel frame: name and Close stay, only the body scrolls, the chart makes room | verified | verified | verified | verified | cp_*; flows `chart`, `ten` | Timeframes note names an internal file (findings) |
| 17 | 54–56 | Chart menus, layouts, replay, quick search | menus in place, named for screen readers, Escape returns | verified | verified | verified | verified | cm_types, cm_indicators, cm_layouts, cm_replay, cm_quick; drawing cases | - |
| 18 | 57–90 | Setups, seven methods × Today, Full table, How it works, a stock | method tabs, three views, the day's meaning first | verified | verified | verified | verified | su_<method>_today, _table, _guide, _x; flow `setups` | - |
| 19 | 57–90 | Setups, what is special to each method | cycle map, bases, checks in the method's own words | verified | verified | verified | verified | su_kell_table, su_livermore_x, su_zanger_x; flow `setups` | Nifty 500 comparison missing for some Livermore rows (findings) |
| 20 | 91–95 | Stage, five presets, stock, guide, thresholds | four stage colours everywhere, provisional weeks marked | verified | verified | verified | verified | st, st_p1 to st_p5, st_detail, st_guide, st_thr; flow `stages` | - |
| 21 | 96–102 | Trendline, eight statuses × weekly and daily, stock, guide, method, test | status and interval always named; past-test result first | verified | verified | verified | verified | tl, tl_w1 to tl_w7, tl_day, tl_d1 to tl_d7, tl_detail; flow `trendline` | - |
| 22 | 103–111 | Daily, nine views | nine tabs, session always named, historical sessions kept on the way back | verified | verified | verified | verified | da_*; flow `daily` | - |
| 23 | 112–125 | Structure: rotation, heatmap, breadth, history, index | follow one index, keyboard points, index in one view | verified | verified | verified | verified | ms, ms_heat, ms_breadth, ms_history, ms_index; flow `structure` | - |
| 24 | 126–128 | Explain, stock drawer, AI | drawer with price and date; AI says what it reads before sending; findings apart from prose | verified | verified | verified | verified | op_explain, da_glance, sh_ai, sh_ai_chat; flows `explain`, `assistant` | No live question was asked |
| 25 | 129–139 | Assumptions, Jobs | estimates apart from projections, reasons required as before, jobs in one table | verified | verified | verified | verified | sh_as1 to sh_as3, sh_jobs; flows `assumptions`, `jobs` | No job was run; no value was saved |
| 26 | 140 | every view in dark | greys and edges, theme changed with a menu open, a table moved and a line drawn | verified | verified | verified | verified | any id with `_dark`; flows `theme`, `chart` | The TradingView embed as above |
| 27 | 141 | 320, 360, 390, 400, 430 px, and a phone on its side | first content higher, bar clear of the last row, long names in two lines | verified | verified | verified | verified | any id at `__400`; `flows/w_<page>_320.png`, `_844.png`; flow `widths` | Emulated in Chromium; not held in a hand |
| 28 | all | keyboard, names, slow, failed and empty answers | real tab rows, focus shown, larger touch areas, words for each state | verified | verified | verified | verified | `flows/fail_*`; axe, flows `keys`, `states` | Two moderate axe notes on landmarks (final checks) |
| 29 | all | everything again | - | verified | verified | verified | verified | all; [final-checks.md](final-checks.md) | - |
| 30 | all | delivery | these four files | n/a | n/a | n/a | n/a | all; [summary.md](summary.md) | Not committed, not deployed |

## How many
| | In the reference | In the app now |
|---|---|---|
| Opportunities lists | 46 | 46 |
| Technical tabs | 6 | 6 |
| Stock pages in the chart | 13 | 13 |
| Chart side panels | 18 | 18 |
| Setup views | 28 | 28 |
| Stage presets | 5, and all stocks | the same |
| Trendline statuses | 8 × 2 | 8 × 2 |
| Daily views | 9 | 9 |

## Run it again
```bash
cd backend && source scripts/bench_env.sh          # bench only: API on 3012, this interface on 5184, the one before on 5185
.venv/bin/python scripts/trading_ui/run.py --side new --sizes 1440,400 --themes light,dark --quiet [ids]
.venv/bin/python scripts/trading_ui/audit.py        # layout faults, grouped
.venv/bin/python scripts/trading_ui/compare.py --prove --sizes 1440
.venv/bin/python scripts/trading_ui/flows.py --size 400 [names]
.venv/bin/python scripts/trading_ui/exports.py
scripts/e2e_drawings.sh E15 E18                    # drawing cases; starts and stops its own servers
```
