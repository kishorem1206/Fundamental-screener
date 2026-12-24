# Full analysis validation: what was fixed

Follows [VALIDATION_REPORT.md](VALIDATION_REPORT.md) of 23 December 2026. The numbers in brackets are that report's own.

## Result in short

- **Every fault listed in the report has been fixed in code**, apart from the ones under "Still open".
- The 36 companies were run again on the test database, with free models only, and the new reports were checked.
  Production data was not changed, so production reports change only when a company is analysed again.
- Reading the new reports turned up ten more faults. They are fixed too, and listed below.

All 36 runs finished. Sun Pharma's last step, drawing the report, failed because code was being edited while it ran; the report was
drawn again afterwards. 28 reports were read in full. For the last eight (Sun TV, Concor, eClerx, Bharti Airtel, Page Industries,
Oberoi Realty, Shree Cement and JK Paper), the text was searched for the known faults, and the scores, figures, risks and industry
cards were read, but not every page.

## 1. Wrong figures

| # | Fault | Now | Seen in the new reports |
|---|---|---|---|
| 1.1 | Revenue-based figures disappeared | Yearly statements come from Screener; Yahoo is no longer needed | Britannia: ROCE 56.0%, gross margin 41.9% |
| 1.2 | Balance-sheet figures from years ago | One reader for all period labels; latest means latest | IndiGo debt/equity 17.47x (was 1.19x) |
| 1.3 | US dollars read as rupees | Statements are Screener's, in rupees | Infosys revenue ₹1,78,650 Cr, EV/EBITDA 9.66x (was 925.6x) |
| 1.4 | P/E too low for groups with outside shareholders | P/E is Screener's everywhere | Godrej Industries 23.30x, L&T 31.20x, Indian Hotels 62.70x |
| 1.5 | Points lost for a fall "in one quarter" that took longer | A fall counts only between two quarters in a row, and the report names both and the points | JSW Infrastructure: 83.61% (Mar 2026) to 73.93% (Jun 2026), −6.0 |
| 1.6 | Run-rate ROE too low for lenders with subsidiaries | Profit and equity on the same basis | Kotak 11.6% (was 8.6%) |
| 1.7 | Wrong book value per share | Shares follow from Screener's EPS; a half-year is not a year | Godrej Industries ₹331.71 for March 2026 (was ₹184). The report's ₹358 is September 2026 |
| 1.8 | Net debt larger than borrowings | Debt and cash from the same Screener balance sheet | Coromandel ₹1,146 Cr (was ₹6,106 Cr) |

**The day of a split or bonus** (Bosch) is now guarded. Multiples of old prices, returns, averages and RSI are left out for that day,
with the reason printed.

## 2. Statements that contradicted the page

- The cover shows the computed rating.
- The AI text is written by Groq's models only and names the model. When their daily limit is used up, the section is left out and says so.
- Each AI sentence is checked against the report's own figures. The ones that contradict it are removed, and the report says how many.
- Lenders and insurers no longer get industrial tests. Drivers and segments follow the company's own industry and its NSE filing.
- Margin trends name the years they compare. Growth is not calculated across a loss. A negative value stays visible but has no weight in the blend.

## 3. Missing or badly shown

| # | Fault | Now |
|---|---|---|
| 3.1 | Key industry figures missing | Filled where the app could read them: NPAs and credit cost for lenders, premiums and market share for insurers, assets for fund managers, occupancy and room rates, fleet and seat-kilometres. The rest are listed by name as not found |
| 3.2 | Operating figures stop at June 2026 | Partly fixed, see "Still open" |
| 3.3 | Deep report results fail to update | New NSE address; the same file is saved once |
| 3.4 | "No deep report has been built" when it had been | The report waits for the build, and the wrong answer is no longer kept |
| 3.5 | First PDF had no price chart | The report reads the analysis it belongs to |
| 3.6 | Print layout | Same size with and without charts, 16 to 26 pages |
| 3.7 | Small items ("43th", "&nbsp;", code names) | None left in the new reports |

## Found while reading the new reports, and fixed on 24 December

1. **The industry card was missing from every report.** A word was missing in a query I had changed the day before. It shows the industry's
   drivers, official volumes, the company's operating figures and what management said.
2. **Summary of the earnings call.** It said "guidance reiterated" for remarks nobody had made. It now gives only figures somebody stated,
   each once. Analysts' questions are left out, and "15 to 20 basis points" is no longer printed as 15 to 20%.
3. **Loss-making business units.** The good and bad cases were the wrong way round (BPCL's exploration unit).
4. **Order book ÷ revenue** was missing for BEL and L&T although the order book was printed. They are 2.53x and 2.68x.
5. **Profit and loss score.** On a first analysis it was ranked without peers, and later against the previous run's peers.
6. **Kotak's report lost all its research cards** to one passing error. Each part is now tried twice and the reason is logged.
7. **Infosys's transcript was skipped** because it names no quarter. The quarter now follows from the date of the call.
8. **The same measure under two names** is one row (IndiGo's seat-kilometres).
9. **Wording:** units ("₹3,754 Cr", not "3,754 INR Cr"), "Stage null", and measures "not found" where it said the company does not state them.
10. **Analysts' rating "None"** (Page Industries, Sun TV). Yahoo sends the word "none" when it has a price target but no rating. The report
   now says "No rating given".

## Checked against Screener

Checked on 24 December 2026 against Screener's own pages, read separately from the app. A P/E counts as equal within 5%, because the app
uses the last close and Screener a live price. A company is left out where neither side has a figure.

| | P/E | ROCE | Promoter holding |
|---|---|---|---|
| 27 re-run companies, test database | 25 of 26 | 27 of 27 | 25 of 25 |
| 60 others, production, picked at random | 44 of 52 | 55 of 60 | 55 of 57 |

Bosch differs on the test database only because its price fell by 10.55% that day. The 11 production companies that differ:

- **The company stopped giving consolidated figures (4):** CERA, DHATRE, JYOTHYLAB and GPTHEALTH. Screener's consolidated page
  stays at an old year, and production still holds it. The new code uses the standalone page when that one is newer, so the next read
  puts it right. About 135 companies are in this position.
- **Not read since the September results (3):** INDUSINVIT, ASIANTNE and MONOLITH. For 260 active
  companies the last read is older than 15 October 2026; how many of them have reported since was not checked.
- **The price moved during the day (2):** BUILDPRO and SUPREME.
- **Screener changed the figure after the app read it (2):** SHAILY's ROCE (29.3 to 29.4) and ATL's promoter holding (67.17 to 68.58).

## Still open

- **Operating figures for September 2026** are missing for some companies, among them Infosys, L&T, BEL, NTPC and Wabag. They are read by
  Groq's free models, whose daily limit was used up by 36 analyses in two days. The app then keeps the older figure with its date,
  because the small local model is not trusted with numbers.
- **AI text** is left out of many of the 36 reports for the same reason.
- **Measures the app does not find**, such as same-store sales, EBITDA per tonne and Sun Pharma's R&D share, stay named as not found.
- **Infosys shows two utilisation figures** for June 2026: 82.1% from its fact sheet and 84.9% from the call. The definitions probably differ
  (with and without trainees); this was not checked.
- **Bosch on the day of its split** cannot be read again as a normal day until its stored prices are adjusted.

## Choices for the owner

Settled by the owner on 24 Dec 2026:

- **P/E read two ways.** Indian Hotels at 62.7x reads "GOOD" by hotel levels while a flag says "Very High Valuation" (above 50x for every
  company). Both stay, and each now says why the other differs.
- **Small pledges.** A pledge of 0.01% cost the same 1.5 points as one of 10%. Up to 10%, the cost is now in proportion: 1.5 at 10%, 0.15
  at 1%, nothing at 0.01%. The extra point for a rising pledge is scaled the same way. Above 10% nothing changed.

Still open:

- Production still holds results made before these fixes. Scores move when the companies are analysed again.

## How to run it again

Scripts are in `backend/reports/bench/validation-rerun/` (not in git): `run_each.sh` runs the companies one by one, `readrep2.py` prints a
report's text and `vs_screener.py` compares with Screener. They refuse to run on production, except the read-only comparison.
