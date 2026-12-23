# Full analysis, one company per industry: validation report

23 December 2026. 36 full analyses, one for each sector framework that has a listed company. Every page of each report was read and
checked against Screener's own page (fetched separately) and against the other pages of the same report. No app code was changed.

## Result in short

- **Statement figures are right.** Quarterly sales and profit match Screener in 576 of 576 checks, ROCE in 32 of 32, and FY26 sales
  appear correctly in the profit bridge in all 36.
- **Several calculated figures are wrong, and some of them are scored.** Section 1 lists eight, each with its cause in the code.
- **The AI text is not reliable once the free Groq limit runs out.** 31 of the 36 were written by the small local model.
- **The figures that matter most for an industry are often missing**, most of all for lenders, cement, hotels, retail and property.

The reports are in `backend/reports/bench/industry-2026-12-23/`, one PDF per company (not in git).

## How it was run

- On the test database, refreshed from production the same morning. Production was only read.
- Free models only; the Claude key was blanked in the process, and no Claude call was made.
- **Two known faults (1.1 and 3.3) were worked around in the test runner**, because they would have hidden everything behind them.
  Britannia was also run without the workarounds: `BRITANNIA-as-the-app-is-now.pdf` is what the app produces today.
- That workaround (Yahoo's "Operating Revenue") makes the revenue card too low for TVS (-15%) and Coromandel (-36%). Those two gaps are
  not the app's own error.
- NTPC and HDFC AMC were run twice, because the Mac lost power during the first attempt.

**Not covered:** one company per industry is a sample. I read the Editorial Report PDF, not each dashboard tab or the separate Deep Report
PDF. Gold Loans, Renewable Energy, Industrials and Electronics have no listed company mapped to them, so they were not run.

## 1. Wrong figures

| # | Fault | Evidence | Cause | Reach |
|---|---|---|---|---|
| 1.1 | Revenue-based figures disappear | Britannia as the app is now: "Latest revenue: not disclosed", ROCE blank in 4 places, gross margin gone | Yahoo stopped sending Total Revenue and EPS for Indian stocks; `yfinance_client.py:213` has no other source | Every new analysis |
| 1.2 | Balance-sheet and cash-flow figures from years ago, **scored** | IndiGo debt/equity 1.19x "GOOD" is March 2016; now about 17x. CreditAccess total assets ₹5,114 Cr is 2018; now ₹34,450 Cr | Periods are sorted as text, so "Mar 2016 (S)" comes after "2026-09-30" (`balance_sheet_intelligence/snapshot.py:29`, `cash_flow_intelligence/snapshot.py:25,76`, `metric_store.py:338`) | 85 companies; 4 of the 36. SBI Life and Page show the right period, but with blank cash-flow items and a "consolidated" label |
| 1.3 | US dollars read as rupees, **scored** | Infosys revenue card ₹2,016 Cr (actual ₹1,78,650 Cr), EV/EBITDA 925.6x | Yahoo gives Infosys and HCLTech in USD; the currency is never read | Those two of the nine I checked. HCLTech in production: 1,379.8x |
| 1.4 | P/E too low for groups with outside shareholders, **scored** | Godrej Industries 14.9x "EXCELLENT" (Screener 23.3x), Airtel 32.3x (37.1x), Indian Hotels 53.4x (62.5x), L&T 28.1x (30.9x) | NSE's P/E divides by total group profit, including the part owned by others | Any such group |
| 1.5 | Points lost for a fall "in one quarter" that took longer, **scored** | Airtel and IndiGo lose 6.0 points for a change over a full year, JSW Infrastructure over six months. The report never mentions the deduction | The detector compares stored rows without checking the gap (`shareholding_client.py:105`) | 32 of 35 such events in production; 5 companies scored on one now |
| 1.6 | Run-rate ROE too low for lenders with subsidiaries, **scored** through two related ratios | Kotak 8.6%; on one basis it is 11.6% | Standalone profit is divided by consolidated equity (`bank_roe_engine.py:239`, `routes/analysis/bank_roe.py:45`) | Lenders with sizeable subsidiaries |
| 1.7 | Book value per share wrong in the "Historical P/B" value | Godrej Industries ₹184 (actual ₹358). "FY26" values are really September 2026 | Shares are derived from total group profit; the half-year is treated as the year (`research_more.py:273-281`) | Groups with outside shareholders; the label is wrong everywhere |
| 1.8 | Net debt larger than total borrowings | Coromandel: net debt ₹6,106 Cr, borrowings ₹1,506 Cr | Yahoo's debt figure is used beside Screener's | Seen once |

Bosch's P/E of 1,218.8x is a one-day case: its split and bonus took effect on the day of the run. Nothing guards against that first day.

## 2. Statements that are wrong or contradict the page

**The cover rating.** "Investment view" shows the AI's own rating, not the computed one (`EditorialReport.tsx:512`). They differ in 29 of 36.
JK Paper's cover reads "STRONG" beside "WATCH" and "a business under pressure on several fronts".

**The AI text.** Groq's daily limit was reached at 10:00. The local model wrote the other 31 and only ever answered STRONG (26) or WEAK (5). The
report does not say which model wrote it, and the run log names the Groq model regardless. Examples:

| Company | AI text | The same report |
|---|---|---|
| TVS Motor | "holds more cash than borrowings" | Net debt ₹28,865 Cr |
| BEL | "strong cash generation" | Cash flow is the weakest score, 25.3 |
| Godrej Industries | P/E 14.9 "is above the peer aggregate of 18.72" | It is below |
| Oberoi Realty | P/E 24.36 "is above the peer aggregate of 32.59"; "growing cash conversion" | It is below; operating cash flow fell from ₹2,163 Cr to ₹1,380 Cr |
| Airtel | "CFO has fallen slightly" | Rose from ₹98,332 Cr to ₹1,22,230 Cr |
| PB Fintech | "a fair value of around 70-80 P/E ratio" | Invented; no such input |
| L&T | Debt/equity "declining from 1.24 to 1.24" | - |

Nine or more also use phrases such as "solid investment opportunity" or "cautious buy", which read as recommendations. Groq's own text had
errors too: Britannia went from "markedly expensive" to "attractive at a fair valuation" in two runs 25 minutes apart.

**Tests that do not fit the business**
- Lenders and insurers get industrial tests: "earnings barely cover interest", "watch capex cycle", negative operating margins, and FCF/PAT of
  211% that "enables dividends" (Kotak). LIC Housing's debt/equity of 6.5x is both "GOOD" and a high-severity risk.
- For NBFCs the "Cash flow" score is really profit margin (`scoring.py:682`). LIC Housing's cash flow is its "strongest dimension" with
  operating cash flow of -₹8,504 Cr.
- Industry drivers describe another business for Coal India (oil refining), HDFC AMC (a lender), eClerx (cargo and passengers), Indian Hotels
  and Trent (online orders). Sun TV gets fabricated-metal output because "casting" matches "broad**casting**" (`official_data.py:42`).
- "Segments" leaves out the main business of Coal India, NTPC and BPCL (TradingView data). The right NSE segments are used elsewhere in the
  report for NTPC and BPCL.

**Wording rules that mislead**
- "Expansion" or "Compression" compares the latest year with the *first* year on file and does not say so. Coromandel reads "Expansion" while
  its margins have been falling.
- "Each rule was actually checked" is printed although 3 of the 12 are marked "Not available".
- A normal 25-26% tax rate is flagged as a one-off when an earlier quarter bent the average (CreditAccess, Coromandel).
- Growth is calculated across a loss: BPCL "+359.6%", IndiGo "-689.5%".
- "Asset liquidation supported" is said of Cummins, which has almost no debt and ₹1,734 Cr of operating cash flow.
- Valuation peers are said to share the NSE industry when they do not (Bajaj Finance for L&T, Container Corporation for JSW Infrastructure).
- Negative values stay in the blended fair value (NTPC DCF -₹43, Godrej Industries -₹323).
- Yahoo's "consensus forward EPS" is one quarter's figure (Britannia ₹30.52). "Volume vs average 3%" is a part-day figure.

## 3. Missing or badly shown

1. **Key industry figures missing:**

   | Industry | Missing |
   |---|---|
   | Housing finance, microfinance, NBFC | Gross and net NPA (Cholamandalam has these), capital adequacy, credit cost, AUM growth |
   | Life insurance | Persistency, new-business margin |
   | Asset management | No framework at all; every metric reads "N/A" |
   | Cement, steel, coal, paper | Volumes, per-tonne figures |
   | Hotels, retail, property | Occupancy and room rate; same-store sales and store count; pre-sales and collections |
   | Pharma, refining, two-wheelers | R&D and US sales share; refining margin; unit volumes |

   Several are printed elsewhere in the same report, in Screener's company overview.
2. **Operating figures stop at June 2026** although September results are out (Infosys, L&T, Britannia, eClerx, NTPC, Wabag, most of Airtel).
3. **Deep report results fail to update.** NSE moved its archive to a new address, and the app tries to save the same file twice
   (`bie/documents.py:39`). Worked around in this run.
4. **"No deep report has been built" when it had been** (Tata Steel, Airtel). For Tata Steel the log shows the build and the report blocking each
   other in the database. The wrong answer is then cached for 6 hours.
5. **The first PDF of a stock has no price chart or peer-performance chart** (30 of 36). They need a completed analysis, and the PDF is drawn
   just before the run is marked complete.
6. **Print layout.** The same report prints at about 40 pages, or about 22 with much smaller text once those charts are present. Many pages are
   half empty and column headings break mid-word.
7. **Small items:** "43th", raw "&nbsp;" and "&#8377;", code file names in the text, Airtel's market share printed as "0.4", "generated -".

## 4. Company by company

"Fine" means the figures agreed with Screener and the text did not contradict the page, apart from the faults that affect every report.

| Industry | Company | Main problems found |
|---|---|---|
| Banks | Kotak Mahindra Bank | 1.6; industrial tests; revenue card differs from the chart |
| Housing finance | LIC Housing Finance | Revenue card ₹8,550 Cr against ₹28,838 Cr; "cash flow strongest"; NPA and capital ratios missing |
| Microfinance | CreditAccess Grameen | 1.2 (2018 balance sheet); ROCE not from Screener; guidance misread as "cost to income 4%" |
| NBFCs | Cholamandalam | "Debt reduction" while borrowings rose 21%; cost-to-income 55% against the company's 38.5% |
| Insurance | SBI Life | "Margin expansion" with margins falling; motor/health-type ratios listed for a life insurer; P/B missing |
| Auto ancillaries | Bosch | One-day split effect; 1.2 (2015) |
| Automobile | TVS Motor | False cash claim; finance arm's debt not explained; an unrelated peer distorts the chart |
| Specialty chemicals | Pidilite | Fine |
| Chemicals | Coromandel | 1.8; growth called fully organic in a year goodwill jumped after an acquisition |
| Mining | Coal India | Wrong drivers; main segment missing |
| Metals | Tata Steel | "No deep report"; "strong growth" with sales down 2% a year |
| Infrastructure | JSW Infrastructure | 1.5, 1.7; order-book measures shown for a port |
| Construction | L&T | 1.4; finance arm's debt not explained |
| Utilities | VA Tech Wabag | "Margin expansion" with margins down; order-book figures good |
| Power | NTPC | Negative DCF; main segment missing; profit lifted by a tax credit, not mentioned |
| Defence | BEL | False cash claim; fair value rests on DCF alone (₹86) |
| Capital goods | Cummins India | "Asset liquidation" label; two quarters of falling margin not mentioned |
| IT | Infosys | 1.3; operating figures otherwise very good |
| Fintech | PB Fintech | Invented fair value |
| Healthcare | Sun Pharma | September profit down 36%, not mentioned in the AI text |
| Consumer goods | Britannia | 1.1; AI view changed between runs; volume growth shown as both 13% and 9% |
| Consumer durables | Havells | AI calls the P/E high against peers; it is lower |
| Retail | Trent | Figures fine; store measures missing |
| Media | Sun TV | Wrong driver; cash logic backwards in the AI text |
| Hotels | Indian Hotels | 1.4; hotel measures missing |
| Aviation | IndiGo | 1.2 (2016 debt ratio), 1.5; profit section blank |
| Logistics | Container Corporation | "High cash conversion" against a low-conversion flag |
| Services | eClerx | Wrong driver; otherwise fine |
| Telecom | Bharti Airtel | 1.4, 1.5; false cash-flow claim; operating figures very good |
| Textiles | Page Industries | Cash-flow section mostly blank |
| Real estate | Oberoi Realty | Two false AI claims; lists net debt and cash ratios as missing although it shows the inputs |
| Cement | Shree Cement | Figures fine; volume measures missing |
| Forest materials | JK Paper | Cover "STRONG" with profit down 77% in three years |
| Oil & gas | BPCL | Main segment missing; growth across a loss |
| Diversified | Godrej Industries | 1.4, 1.7; negative DCF in the blend |
| Generic (asset manager) | HDFC AMC | 1.2 (2022); no framework; lender's drivers |

## 5. Suggested order of fixes

1. **Wrong inputs:** 1.1 (use Screener's sales and EPS), 1.2, 1.3 and the archive address (3.3). Small changes, largest effect.
2. **Wrong scores:** 1.4, 1.5, 1.6 and 1.7, then rescore the affected companies. These move scores, so they need your decision first.
3. **Cover and AI text:** show the computed rating, name the model used, and check the AI's comparisons against the figures. If only the local model
   is available, leave the AI section out.
4. **Tests by business type:** switch industrial tests off for lenders and insurers; correct drivers and segments.
5. **Missing industry figures**, starting with lenders.
6. **Charts and print layout.**
