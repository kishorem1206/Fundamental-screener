# Trading redesign: faults found and not changed

The brief asks for data and rule faults to be listed, not quietly corrected. "Before too" means the old interface shows the same.

| Where | What | Before too |
|---|---|---|
| Every page | The line that names full analyses under way lay behind the frame. **Fixed 27 Dec**: it is part of a status line at the foot of every page | yes |
| Assumptions, ITC, Tata Steel, Kajaria | "Acquisition cash paid", an amount in rupees, was shown as a percentage. **Fixed 27 Dec** on the page, in its edit box, in Explain, the deep report and its workbook: ITC reads ₹4,175 crore. No own figure had been saved for it | yes |
| Chart, Timeframes panel | The note about the rules names an internal documentation path | yes |
| Elliott Wave | No stock passes the strict rules on any timeframe; 23 are developing. This comes from the rules, not the page. Whether to loosen them is the user's decision | yes |
| Setups, Livermore | **Not a fault.** The 93 rows without a comparison with the Nifty 500 are the stocks every method leaves out: 48 not traded lately, 45 with too few sessions. Each gives its reason; none that was read lacks the index | - |
| Stock drawer | The combined score can be older than the other readings (on the bench 31 Oct against 24 Dec). Each reading shows its own date | yes |
| Assumptions, Ratios by industry | "Vehicle manufacturers" and "Hospitals" appear twice: once as an industry, once as a business model. The kind is now part of the spoken name | yes |
| Any page, while a job runs | The job's window lay over what was under it. **Fixed 27 Dec**: jobs show in the same status line, and the page ends above it | yes |

## Tests that already failed
- `backend/tests/markets/test_daily.py::test_the_session_table_follows_its_formulas`
- `backend/tests/technical/test_elliott_reference.py` for `HDFCBANK-1W` and `ITC-1M`
- Browser drawing cases E15, E17 and E29 (`backend/scripts/e2e_drawings.py`); see [final-checks.md](final-checks.md).
