I checked all 23 pages against Screener, the company's NSE filings, its November presentation, the call transcript and the app's stored data. **Most copied figures are right, but the report should not be relied on as it stands.** Several headline conclusions are wrong, and the 84.9 score leans on one of them. I changed nothing.

## The biggest faults
| # | Report says | What the sources show | Cause |
|---|---|---|---|
| 1 | "3-year CAGR 24.69%", profit 63.6% | This is **one year's growth**, FY25 to FY26. Screener leaves 3-year growth blank. The company's FY24 carve-out accounts give 21.4% a year over two years. | [engine.py:95](backend/app/fundamental/calculations/engine.py#L95) uses whatever years exist but keeps the "3-year" name |
| 2 | ROCE fell from 59% to 48%: "deterioration" | The company reports a **rise, from 30.5% to 40.9%**. The 59% is inflated because the company was an empty shell in FY24, which halves average capital. | Both are Screener's standalone figures; its consolidated ROCE is **43.8%** |
| 3 | Revenue growth guidance "10–15% (FY27)" | Management said **30–35% for FY27** and 10–15% for **FY28**. | Transcript misread; all versions are stored |
| 4 | "Order book: 30–35 crore"; order book/revenue "not measured" | The order book is **₹1,993.6 Cr**, up 93%, or about 1.16× FY26 revenue. | The app has stored the figure, but the report doesn't use it |
| 5 | Net debt ₹106 Cr, 0.33× EBITDA | The company reports **net cash of ₹123 Cr**. | The app ignores ₹210 Cr of current investments and counts leases as debt |
| 6 | March quarter "QoQ" +22.3% sales, +36.5% profit | This compares March with September. December works out at about ₹472 Cr sales and ₹53 Cr profit, so the real changes are about **+8% and +34%**. | December 2025 is missing on Screener, and [growth.py:18](backend/app/fundamental/calculations/quarterly_intelligence/growth.py#L18) ignores gaps |

**Effect on the score:** growth (98.1) carries 24% of the total. Without it, the other five parts average **80.8**. With the app's own neutral 50 for missing growth, the total is **73.4**. The ROCE and net debt faults also feed the score; I haven't measured those.

## Page by page
| Page | Finding |
|---|---|
| 1 | Price, market cap, 52-week range and revenue are right. P/E 22.2 matches Screener, but "last four quarters" does not: those earnings (₹268 Cr) give about **18.5×**. I couldn't work out how Screener gets 22.2. |
| 2 | The P&L bridge is right. "Trailing 1 year" covers only the period since listing on 30 July 2026. The AI quotes a cash-flow score of 100; the score table says 92.4. |
| 3 | Growth and ROCE rows are wrong, as above. Screener's text calls it "wholly owned", but the public now owns 31%. |
| 4–5 | Quarterly figures match. Rounding distorts some changes: profit YoY is 48.2%, not 50.0%, and QoQ is 17.3%, not 18.2%. |
| 6 | The FY25 and FY26 P/E points (48× and 29×) use the 31 July 2026 price, from after both years ended. |
| 7–8 | "5-year average" margin covers two years. Doubling times rest on fault 1. The "consolidation-to-standalone" ratio of 0.96 is upside down. FY26's ₹9.4 Cr exceptional loss isn't mentioned. |
| 9 | Working-capital days are right. "EBIT margin × turnover" gives 32%, not the 48% ROCE beside it. It says short- and long-term debt can't be split, but the app stores ₹86 Cr and ₹29 Cr. Contingent liabilities (₹4.7 Cr) are in the annual report. |
| 10 | Cash flow and the ₹18 Cr dividend are right. "3-year cumulative" covers two years. It misses that other current liabilities, mainly customer advances, rose from ₹181 Cr to ₹390 Cr, which helped cash flow. |
| 11–12 | Score arithmetic is right. PEG 0.34 rests on fault 1. EV/EBITDA 15.8 uses FY26 profit and ignores investments; adjusting both gives about 11.8. "No full-year results on file" contradicts the rest of the report. |
| 13–14 | Peer figures match except Lloyds: its 53.8% is also one-year growth, and the 3-year figure is about 61%. The price chart leaves out two of the six peers. |
| 15–16 | The annual report lists **6 subsidiaries**, not 5 (OMGM, Italy is missing). It cites a BRSR filing, but page 18 says none exists. The company files as a single segment, which the report should say. Rajendra Kumar Arya is listed as a director despite leaving on 4 November. "2026-07-31" is not a quarter-end. |
| 17 | Returns, RSI, 50-day average, volume, Nifty P/E, GDP, inflation and bond yield are all right. "No data" on trends really means too little price history. |
| 18 | "Revenue grew 24.7% a year over three years" is wrong. "0 risk flags" sits beside an AI warning about ROCE. |
| 19–20 | "Revenue ₹35 crore" and "₹30–35 crore" are for recycling machines only, and so is the "doubling". ₹2,500 Cr is maximum capacity, not guidance. The H2 estimate of ₹1,200–1,300 Cr is filed under "Other". |
| 21–22 | The AI repeats faults 1 and 2. "Strong moat" has no evidence in the report, though the company claims 40.7% of the Indian market. |
| 23 | "Nothing displayed as a number is invented" is fair, but several labels are wrong. |

**Left out, though the company publishes it:**
- Exports are 42% of FY26 revenue.
- The largest customer is 2.1% of revenue.
- Aftermarket sales were ₹54 Cr in Q2.
- Second-quarter EBITDA margin fell from 20.7% to 19.4%.

**Layout:** there is no section 01 heading, cards split across pages, and pages 6, 14 and 22 are largely empty. Rules that did *not* trigger are bulleted as if they had. Raw text such as "BALANCE_SHEET" and "₹-1396Cr" shows through.

**Not confirmed:** the machinery production index, the CANSLIM, Combined and relative strength scores, and foreign investors' −2.99% (I get −2.83%).

## Is it only this company?
No. These are upper limits, not confirmed errors:
- **ROCE:** up to 63 companies meet the condition that switches it to standalone.
- **Quarter gaps:** 132 of 2,214 companies have one, though some may simply report half-yearly.
- **Growth:** 2 of the 52 latest full analyses have under four years of data.

## Proposed fixes
1. **Figures that affect scores:** growth labels and missing years, ROCE basis, quarter gaps, and net debt including investments.
2. **Guidance and order book:** correct year, correct product line, and use of the stored order book.
3. **Contradictions and labels:** BRSR, directors, subsidiaries, AI cash score and P/E wording.
4. **Layout.**

Questions for you:
1. Shall I start with group 1? I recommend it because it changes scores; I'd show you before-and-after scores on the test database first.
2. When growth has too few years, should it be left out of the score or count as a neutral 50? I suggest leaving it out and saying so in the report, because 50 penalises a company just for being new.

The seven weekly jobs from earlier are still running.