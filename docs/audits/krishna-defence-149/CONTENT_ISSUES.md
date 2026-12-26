# Krishna Defence, report FA-2026-000149: figures and words that do not fit together

**All settled on 27 December 2026, for every company: see "Outcome" below.** The rest of this page is the finding as it was written on
26 December, before anything was changed. Page numbers are those of the original 36-page PDF.

Snapshot: analysis started 26 Dec 2026 16:02:09 UTC; deep report 16:04:51 UTC. All statement figures are consolidated. Codes in brackets are the saved fields.

## Outcome, 27 December 2026
No score, weight, limit or industry rule was changed: the overall score is the same in all 52 saved reports (Krishna Defence 80.7).

| # | Now | Where it is done | Test |
|---|---|---|---|
| 1 | "All three displayed multiples are below their respective peer benchmarks." The direction is worked out in code; a mixed result names each multiple. The score of 28.9 is said to be against fixed ranges, not peers | `reporting/facts.py`, `llm/claims.py` | `test_report_facts.py` |
| 2 | Borrowings (₹2 Cr from ₹10 Cr), the current ratio (3.99x from 4.01x) and the September position are three sentences. A right number under a wrong name is refused | same | same, with sentences made wrong on purpose |
| 3 | Price is NSE's official close, ₹1,496.50 (−3.03%), everywhere. The last trade keeps its own name and time | `prices/official_close.py`, `reporting/against_close.py` | `test_official_close.py` |
| 4 | The page says "Cash from operations ÷ profit before working-capital changes (cash-flow statement, not the P&L)". Still 156.4% | the page, the score's own rule text, `ai_context.py` | `test_score_breakdown.py`, `test_peer_pe_basis.py` |
| 5 | "₹400–450 Cr", no period, still "not clear from the words" | `interpretation/said_amounts.py` | `test_said_amounts.py` |
| 5b | "Revenue growth of Waveoptix … an associate company, on its own (standalone)" in the highlights, the table and the commentary | same | same |
| 6 | Garden Reach 30.16x and Bharat Dynamics 84.05x in both places, last four quarters for all, with who printed each. The peer multiple is 38.5x (was 39.9x), the peer value ₹1,103 (was ₹1,144), the blend ₹475 (was ₹487). No score uses them | `bie/valuation.py`, `calculations/peer_rank.py` | `test_peer_pe_basis.py` |
| 7 | 56.3% everywhere: ties go up, on the page and in the words | `calculations/display.py` | `test_display_rounding.py` |
| 8 | "No prior call"; "new", "changed" and "no figure to compare" are separate | `interpretation/concall_report_data.py` | `test_said_amounts.py` |
| 9 | One count, from what the page prints: 23 of 23 | `reporting/consistency.py` | `test_consistency_and_data_quality.py`, `test_printed_places.py` |

**Why 22 of 22 stood beside 26.** The first was counted when the analysis ended and held only the figures compared and found equal. The second was
counted when the PDF was made and also held the three names that mean more than one thing. Now both pages read one list, made from the page as printed:
figures in two places or more, those that agree, those that differ, those that cannot be compared (ROCE, free cash flow, debt to equity), and those
printed once. The old 0.5% allowance, which passed a last trade as a close, is gone: two figures agree only if they are the same at the decimals shown.

**The time on the last page.** The page printed the clock of the computer that drew it: 09:34 pm for the first file, and a clock fixed for the
comparison, 02:00 pm, for the second. It now prints the time saved with the analysis: 26 December 2026, 09:32 pm IST (16:02 UTC).

Other things seen, also settled: the industry is named once; the headline is not repeated as the summary; the deal of 26 March 2025 is whole; `bearish_crossover`
reads "MACD crossed below its signal line"; "Strong Candidate" is said in words, on both pages that had it; the full stop; the years of accounts give their first year.
Found on the way and settled: Screener's raw link marks in four company profiles; peers' middle figures rounded twice (50.15 printed as 50.2, now 50.1);
the risk line that still named ₹1,144; the tag "Platform AI" on a sentence of the app's own.

## Summary
| # | Where (page) | What it is | Verdict | Cause |
|---|---|---|---|---|
| 1 | 18, 33 | "higher valuation than peers" | **Wrong** | The check knows "high valuation", not "higher valuation" |
| 2 | 10, 15, 33 | "current ratio of 2.0 from 10.0" | **Wrong** | 2 and 10 are borrowings in ₹ crore; the ratio checks do not include current ratio |
| 3 | 1, 19, 20, 28 | ₹1,490 and ₹1,497 on one day | **Two prices, one name** | Last trade against NSE's official close |
| 4 | 2, 7, 11, 33 | 156.4% where 86 ÷ 53 is 162.3% | **Different definitions, same label** | The 156.4% divides by ₹55 Cr from the cash flow statement |
| 5 | 30, 31 | "400–450 INR" | **Wrong unit** | "crores" was lost when the call was read |
| 5b | 30, 31, 33 | 20% growth without "Waveoptix" | **Scope lost** | The part it is about is only in the quote |
| 6 | 19, 22 | Garden Reach 33.0x / 30.16x, Bharat Dynamics 97.7x / 84.05x | **Different periods, not said** | Full year FY26 against the last four quarters |
| 7 | 4, 33 | 56.3% and 56.2% | **Rounding** | 56.25 is a tie: page rounds up, AI input rounds to even |
| 8 | 31 | NEW without an earlier call | **Misleading label** | NEW is also the word for "nothing to compare with" |
| 9 | 35, 36 | 22 and 26 repeated figures | **Two counts, one name** | Counted at two moments, by two rules |

## 1. "indicating higher valuation than peers"
| | P/E | EV/EBITDA | P/B |
|---|---|---|---|
| Company | 45.00x | 33.86x | 10.21x |
| Peers | 50.1x (all six together) | 54.18x (median) | 10.27x (median) |
| Direction | lower | lower | lower, by 0.6% |

- Field: `ai_analysis.valuation_commentary`, written by gpt-oss-120b. Units x; P/E on the last four quarters, EV/EBITDA on FY26; 24 Dec 2026.
- Path: the three figures are right in the sentence. The conclusion is not. `backend/app/llm/ai_evidence.py`, `_against_multiples`, removes such a claim when every multiple is below the peers', and did remove three others in this report. Its word list (`_DEAR`) has "high", not "higher".
- Test: the saved sentence passes the check (no finding). With "higher" changed to "high", the same sentence is caught.
- Two different things stand side by side: the valuation **score** of 28.9 (against fixed levels: 45x is dear) and the place **among peers** (2nd lowest of 7). Both are right. The saved `valuation_view: VERY_EXPENSIVE` is the first kind.
- To decide: compare each multiple on its own (lower, equal, higher, not available), allow "mixed", and catch every form of the word. Also seen in SJS and Siemens Energy India words; those were not checked by hand.

## 2. "Borrowings fell to a current ratio of 2.0 from 10.0"
| | FY25 | FY26 | Source |
|---|---|---|---|
| Borrowings, ₹ Cr | 10 | 2 | Screener balance sheet |
| Current ratio | 4.01x | 3.99x | `working_capital.current_ratio_series` |

- Field: `ai_analysis.balance_sheet_assessment`. The model was given `borrowings: {latest_year_cr: 2.0, year_before_cr: 10.0}` (`orchestrator.py`, `_borrowings_pair`). It copied the two amounts and gave them the wrong name.
- Path: `_wrong_ratio` in `ai_evidence.py` checks nine ratios; current ratio is not one of them. `_wrong_name` looks only at amounts written with ₹ or Cr, and the sentence has neither.
- Test: the saved sentence passes both checks. It is the only one among the 52 saved reports.
- The report's own 3.99x is consistent in every table. Page 10's borrowings of ₹5 Cr, ₹6 Cr and ₹7 Cr are for 30 Sep 2026: 5 short-term, 6 with rounding, 7 with ₹1 Cr of leases.

## 3. ₹1,490 and ₹1,497 on 24 December 2026
| Figure | Value | What it is | Used on |
|---|---|---|---|
| `nse_quote.last_price` | ₹1,490.00 at 16:00 | last trade | p1 cover, p19 "price against each method" |
| `price_bars_daily.close` | ₹1,496.50 | NSE's official close (its daily file) | p2 chart, p20 fair values, p28 technical and trend |
| Screener's page, read 26 Dec | ₹1,496 | rounded close | P/E 45.0 |

- Not stale and not adjusted: `adj_close` is also 1,496.50. NSE's close is an average over the end of the day, so it differs from the last trade.
- Path: `backend/app/prices/nse_market.py:60` takes `lastPrice` first and `closePrice` only if it is missing.
- **The cover mixes them.** Its market value of ₹2,237 Cr is 1,49,47,746 shares × ₹1,496.50. At ₹1,490 it would be ₹2,227 Cr. "Screener's figure at this price" under the P/E is also about ₹1,496. The day's change of −3.45% is on ₹1,490; on the close it is −3.03%.
- Other figures that move:

| Page | Figure | On ₹1,490 | On ₹1,496.50 | Printed |
|---|---|---|---|---|
| 19 | Discounted cash flow against price | −83.9% | −84.0% | −84% |
| 19 | Peer P/E against price | −23.2% | −23.5% | −23% |
| 19 | Weighted blend against price | −67.3% | −67.5% | −67% |
| 32 | Analyst's ₹1,772 against price | +18.9% | +18.4% | +18.4% |

- Why the cross-check says "no figure has two values": it calls them the same because they are 0.43% apart, inside its 0.5% allowance (`backend/app/reporting/consistency.py:101`).
- To decide: which of the two the report should call "Price". That choice is the user's.

## 4. Cash from operations ÷ operating profit
| | ₹ Cr, FY26 | Source line | Result |
|---|---|---|---|
| Cash from operations | 86 | cash flow statement | |
| Operating profit, P&L | 53 | `pnl_operating_profit` (sales less costs) | 162.3% |
| Profit from operations, cash flow statement | 55 | `cf_sched_op_profit_from_operations` | **156.36%**, printed 156.4% |

- 55 is the profit before changes in working capital: 55 + 44 working capital − 13 tax = 86, which adds up. It is a filed line, and not the P&L's 53.
- The label on page 11 says only "CFO / operating profit", the name used for the 53 on pages 2 and 7. The flag's own data calls it "profit before working-capital changes". The 3-year 69.9% (72 ÷ 103) uses the same line.
- In 50 of the 52 saved reports the two operating profits differ, so the label misleads everywhere.
- To decide: name the denominator on the page, or divide by the P&L's figure. The second would change a score input.

## 5. "400–450 INR"
- Field: `management_guidance` row: `metric revenue, target_low 400, target_high 450, unit INR`, read 26 Dec 2026 15:58:16 UTC from the call of 3 Nov 2026. Quote: "INR400 crores to INR450 crores with the incremental capex that we are doing." No period was given.
- Where the scale was lost: at the reading step. The stored unit is already "INR". The later correction, `guidance_sense.unit_for`, mends only basis points. The highlights list and the table print what is stored.
- Test: 4 rows in 3 of the 52 saved reports have a bare rupee unit beside a quote in crore or lakh: Krishna Defence (1), Suzlon (2), Nippon Life India AMC (1).
- Still uncertain: whether 400–450 is guidance or what the plant could make. The report says "Not clear from the words", which is right.

**5b.** The 20% row's quote says "as a standalone for Waveoptix", an associate. The row has no scope (`scope: null`), so the highlights say "Revenue growth: 20%" as if it were the company's. The AI text on page 33 says "a standalone segment"; Waveoptix is a company, not a segment.

## 6. One peer, two P/Es
| | Market value, ₹ Cr | Profit used | P/E | Page |
|---|---|---|---|---|
| Garden Reach | 24,697 | 748, year FY26 | 33.0x | 19 |
| | | 819, four quarters to Sep 2026 | 30.16x | 22 |
| Bharat Dynamics | 41,048 | 420, year FY26 | 97.7x | 19 |
| | | 488, four quarters to Sep 2026 | 84.05x (84.1 on rounded quarters) | 22 |

- Both prices are of 24 Dec 2026. Only the profit period differs.
- Path: `backend/app/fundamental/bie/valuation.py`, "peer multiple". It uses Screener's P/E, and falls back to the full year for a company whose Screener page header has never been stored. These two have none; the other four have, and agree (46.8 and 46.83, 80.6 and 80.56, 124.4 and 124.42, 83.0 and 82.99).
- Effect: the peer value of ₹1,144 rests on the mean of 46.8 and 33.0 = 39.9x. With 30.16x it would be about 38.5x. Bharat Dynamics is over the 60x limit either way.
- Page 22's note "P/E is Screener's for every company" is not exact for these two: it is market value ÷ Screener's last four quarters.

## 7. 56.3% and 56.2%
- ₹48 Cr to ₹75 Cr is exactly 56.25% (`yoy.sales.2026-09-30`, quarter to 30 Sep 2026).
- The page rounds in the browser (`toFixed`): 56.3. The AI input rounds in Python (`backend/app/fundamental/pipeline/ai_context.py:34`), which takes a tie to the even digit: 56.2.
- Test: `(56.25).toFixed(1)` gives 56.3; `round(56.25, 1)` gives 56.2. Same source, two rounding rules. From rounded crores the second decimal means little anyway.

## 8. NEW without an earlier call
- One call is on file (3 Nov 2026) and `has_previous_call` is false.
- `guidance_extraction.py`, `_compute_status_and_change`, returns NEW in three cases: no earlier call, no matching target in it, or no figure to compare. So here NEW means "first one on file", not "said for the first time".
- 17 of the 52 saved reports show NEW with no earlier call.

## 9. 22 of 22, and 26
| | Page 35, "Repeated figures" | Page 36, "Cross-check" |
|---|---|---|
| Printed | 22 of 22 agree | 26 appear in more than one place |
| Counted | when the analysis ended | when the PDF was made |
| Rule | only those compared and found equal | all in two places or more, also the 3 that are not comparable |
| Of 27 checked | 22 same, 3 not comparable, 2 in one place | 23 same, 3 not comparable, 1 in one place |

- The one that moved is **share price**: when the analysis ended it stood only on the cover, and later in three places. So 22 + 1 + 3 = 26. The three not comparable are ROCE, free cash flow and debt/equity, each explained on page 36.
- Neither count is wrong, but the pages do not say they count differently. The ₹1,490 / ₹1,497 pair is in the second count only, as "same" (see 3).

## Other things seen
| Page | Seen | Note |
|---|---|---|
| 1 | "Capital Goods · Aerospace & Defense · Aerospace & Defense" | industry and basic industry have the same name; both are printed |
| 1 | "A strong operator across most measured dimensions" twice | the executive summary repeats the headline when the AI's own was taken out |
| 24 | The deal of 26 Mar 2025 ends in "…" | cut by this app at 240 letters (`backend/app/reporting/research_context.py`, `_deals`); the full 272 letters are on file |
| 28 | `bearish_crossover` | a code name printed as it is stored |
| 28 | "Strong Candidate" | the Combined Score page's own label; beside "not investment advice" it can read as advice |
| 31 | "One target said more than once is one row" | the note has no full stop |
| 33 | "The model's summary was taken out" | correct and stated openly |
| 35 | "sales, 5 years" under years of accounts | the company listed lately; four years are on file |

## What was checked and is right
| Check | Result |
|---|---|
| 26.3 + 19.7 + 15.3 + 17.0 + 7.0 + 1.4 = 86.7; less 6.0 | 80.7 |
| 100 × 35% + 95.7 × 65% = 97.205 | 97.2 |
| Profitability 89.7 + 7.0 − 7.1 | 89.6 |
| Cash flow 100.0 − 10.0 | 90.0 |
| Balance sheet 99.6 − 10.0 | 89.6 |
| 52 + 47 − 19 days | 80, apart from the 53 working capital days (another basis) |
| P/E 45.0 and ROCE 30.7% | Screener's own, untouched |

## Not settled
- Why the call reader dropped "crores" on this row and kept it on others: that needs the model's raw answer, which is not stored.
- NSE's price was compared inside the app only (quote, daily file, share count). NSE was not asked again.
- The counts over 52 reports are from their saved data, several of which are older than today's rules.
