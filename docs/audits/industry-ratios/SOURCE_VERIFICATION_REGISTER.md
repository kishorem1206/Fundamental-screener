# Source verification register (P4)

Read-only research, 23 Dec 2026, on official sites only: regulators, standard setters, exchanges and companies' own
disclosures. A research agent did the fetching. "Opened" Y means the page or PDF text was read; N means the URL came
back from a search but was not read, so its wording should be confirmed before it is relied on. **✔** marks an item I
re-fetched myself.

**Classes:**
- **A** source-backed (an official definition was found);
- **B** reference framework only (the page's definition, with no official source);
- **C** application-specific (a provider or app choice);
- **D** proposed, or needs your decision.

A threshold with no official source is never A.

**Result** (counted from the tables below):
- **47 grouped definition items:**
  - **15 are A**;
  - **4 are A with a caveat** (A for the definition or label, B for an averaging period or one sub-type);
  - **25 are B**;
  - **3 are C**.
- **13 threshold groups:** **12 are B** and **1 is D**.

**None of the page's good/fair cut-offs has an official source.** The only official numeric anchors are regulatory
floors (RBI PCA, IRDAI solvency control level), which the page does not use and which are far looser than its bands.

## 1. Ratio definitions

R-numbers here are this register's own. The `#` references are positions in `appendix/ratio_dictionary.json`.

| ID | Ratio (page labels) | Page definition | Official source (issuer, date, URL, opened) | What it says | Match | Class | Note |
|---|---|---|---|---|---|---|---|
| S-R01 | ROCE (average capital employed) [#8] | operating income ÷ avg(TA − CL) × 100 | Companies Act Sch. III Div II, Additional Regulatory Information (xiv)(j), MCA notification 24-03-2021, via ICAI's reproduction https://resource.cdn.icai.org/87819bos-280824-annex-final.pdf (Y); MCA original https://www.mca.gov.in/Ministry/pdf/ScheduleIIIAmendmentNotification_24032021.pdf (403). ICAI BoS *Financial Management* ch. 3 https://resource.cdn.icai.org/74775bos60495-cp3.pdf (Y) | Sch. III: ROCE must be disclosed; the company "shall explain the items included in numerator and denominator"; changes over 25% explained; **no formula prescribed**. ICAI: EBIT × 100 ÷ capital employed (TA − CL); average if available | compatible | A | ICAI text is study material; the Jan-2022 Guidance Note could not be opened |
| S-R02 | ROCE [#19] (bands) | operating profit ÷ (debt + equity) | as S-R01 (Y) | ICAI numerator is EBIT | differs | B | If "operating profit" is Screener's pre-depreciation line, the numerator is EBITDA |
| S-R03 | ROCE, 5-yr average [#26] | — | none | — | none | B | |
| S-R04 | Reported ROCE [#1] | provider value | Screener (provider) | — | — | C | your ROCE-from-Screener rule |
| S-R05 | Reported OPM [#2] | provider value | none | — | — | C | |
| S-R06 | Operating margin [#16]; 5-yr average [#37] | **EBITDA ÷ revenue** | SEBI LODR Reg 52(4)(p) and Sch. V Part B (i)(vi), as amended to 14-07-2026 https://www.sebi.gov.in/sebi_data/attachdocs/jul-2026/1784630770711.pdf (Y); ICAI BoS ch. 3 (Y) | LODR requires "operating margin percent" and "Operating Profit Margin (%)" **without defining them**; ICAI gives operating profit ÷ sales (after operating expenses) or EBIT ÷ sales | **differs** | B | The page's EBITDA definition sits nearer EBITDA than official usage, which is close to EBIT |
| S-R07 | EBIT margin [#17] | (OP − depreciation) ÷ revenue | ICAI BoS ch. 3 (Y) | "EBIT ÷ Sales × 100" | compatible | A | |
| S-R08 | EBITDA margin [#18] | reported EBITDA ÷ revenue | No official definition. Proposed Ind AS 118, ICAI exposure draft 06-01-2025 https://asbcomment.icai.org/adminDownload/doc_file1736162706Exposure%20Draft%20of%20Ind%20AS%20118.pdf (N) | the draft would require an "operating profit" subtotal from 1-4-2027 | none | B | not final; watch |
| S-R09 | OCF ÷ OP [#3]; OCF ÷ EBITDA [#20] | same-period CFO ÷ positive OP or EBITDA | Ind AS 7 https://www.mca.gov.in/Ministry/pdf/Ind_AS7.pdf (N) | defines operating cash flow (the numerator only) | compatible (numerator) | B | |
| S-R10 | FCF ÷ profit, 5-yr [#11] | — | none (FCF is not an Ind AS measure) | — | none | B | the FCF formula must be stated |
| S-R11 | Net debt ÷ EBITDA [#13]; EV ÷ EBITDA [#15] | — | No official definition; ICAI CA Journal on Ind AS 116 https://cajournal.icai.org/article-details/ind-as-116-leases (N) | Ind AS 116 replaces lease rent with depreciation and interest, "significantly increasing EBITDA" | none | B | state whether pre or post Ind AS 116, and whether lease liabilities count as debt |
| S-R12 | Interest coverage [#36] | OP ÷ interest | LODR Sch. V (i)(iii) and Reg 52(4)(c) (Y); ICAI: EBIT ÷ interest (Y) | required disclosure when the change is 25% or more | compatible if OP = EBIT | A | |
| S-R13 | Debt ÷ equity [#49] | borrowings ÷ equity | Sch. III (xiv)(b); LODR 52(4)(a), Sch. V (Y); ICAI (Y) | required disclosure | compatible | A | |
| S-R14 | ROE [#29]; ROE (average equity) [#34] | PAT ÷ equity | Sch. III (xiv)(d) (Y); ICAI (Y); LODR Sch. V return on net worth (Y) | — | compatible | A | |
| S-R15 | ROE, 3-yr average [#40] | — | none | — | none | B | |
| S-R16 | Asset turnover [#27, #5] | revenue ÷ (average) total assets | ICAI ch. 3 (Y); Sch. III has net capital turnover, not asset turnover (Y) | — | compatible | A | |
| S-R17 | Debtor days [#32] | — | Sch. III (xiv)(f); LODR 52(4)(n) and Sch. V debtors' turnover (Y); ICAI (Y) | — | compatible | A | |
| S-R18 | Reported receivable days [#9]; reported working capital days [#7]; working capital days [#31] | provider | none | — | — | C | |
| S-R19 | Cash conversion cycle [#6] | receivable + inventory − payable days | components only: Sch. III (e), (f), (g); ICAI (Y) | — | compatible (components) | B | |
| S-R20 | Growth rates [#4, #12, #54, #51, #23] | arithmetic growth | components: revenue from operations (Sch. III, Ind AS 115), PAT | — | none (ratio) | B | |
| S-R21 | Volume growth [#41] | from filings | none | — | none | B | |
| S-R22 | Capacity utilisation [#10] | output ÷ capacity | no regulator definition. CEA lists PLF (N); company example UltraTech https://www.ultratechcement.com/corporate/media/press-releases/financial-results-q1fy27 (N) | — | none | B | CEA's PLF formula not retrieved |
| S-R23 | EBITDA per tonne [#50] | not defined on page | company KPI (UltraTech, N) | two bases exist (EBITDA and operating EBITDA per tonne) | none | B | |
| S-R24 | Order book ÷ revenue [#21, #53] | reported order book ÷ revenue | Ind AS 115 para 120 "remaining performance obligations" https://www.mca.gov.in/Ministry/pdf/IndAS115_2020_10112020.pdf (N) | audited RPO note; contracts of a year or less may be left out (para 121) | differs | B | an order book is a company figure (it may include L1 or unsigned orders) |
| S-R25 | R&D ÷ revenue [#22, #52] | — | Companies (Accounts) Rules 2014 r. 8(3)(B)(iv), board's report states R&D expenditure http://ebook.mca.gov.in/Childwindow1.aspx?pageid=18057&type=RU&ChildTitle=Chapter%20IX%20The%20Companies%20(Accounts)%20Rules,%202014 (N) | the numerator source | compatible (numerator) | B | |
| S-R26 | Margin stability [#30] | — | none | — | none | B | |
| S-R27a | P/B [#24]; dividend yield [#25]; payout [#38] | — | ICAI ch. 3 (Y) | arithmetic only | compatible | A | no "good" level anywhere (S-T13) |
| S-R27b | P/E (normalised) [#14] | price ÷ earnings ex one-offs | ICAI ch. 3 (Y) defines plain P/E = MPS ÷ EPS | no method for "normalised" | differs | B | D-RA-1 |
| S-R28 | PEG [#66]; P/B per point of ROE [#48] | — | none | — | none | B | |
| S-R29 | Gross NPA [#44] | bad loans ÷ gross advances | RBI IRACP Master Circular (UCB version RBI/2021-22/117, 01-11-2021) https://www.rbi.org.in/Scripts/BS_ViewMasCirculardetails.aspx?id=12185 (Y); scheduled-bank 2024 version https://rbidocs.rbi.org.in/rdocs/content/pdfs/12MCPrudential02042024.pdf (N) | 90-day overdue test; "Gross NPAs as percentage to Gross Advances" | exact | A | NBFC norms come from separate directions (not checked) |
| S-R30 | Net NPA [#45] | after provisions | same (Y); RBI glossary https://www.rbi.org.in/scripts/glossary.aspx (Y) | GNPA − (interest suspense + DICGC/ECGC claims + part payments + NPA provisions), on net advances | compatible | A | the page leaves out the non-provision deductions |
| S-R31 | ROA [#43] | PAT ÷ assets (5-yr average) | RBI glossary (Y) | "net profit … on total assets" | compatible | A (definition) / B (5-yr average) | |
| S-R32 | NII ÷ total assets [#46] | — | RBI Trend & Progress 2015-16 (N; download blocked) | NIM = NII ÷ average total assets | compatible | B | class A once the source is opened |
| S-R33 | Net interest margin [#62] | not defined | RBI glossary (Y) | NII ÷ average interest-earning assets | — | A | RBI uses two denominators (S-R32 and S-R33); pick one |
| S-R34 | CASA ratio [#63] | not defined | RBI glossary (Y) | current and savings deposits; share of total deposits (N) | — | A | |
| S-R35 | Deposit growth [#64]; loan/AUM growth [#65] | — | none | — | none | B | |
| S-R36 | Equity ÷ assets [#47] | — | RBI glossary "leverage" (Y); the regulatory leverage ratio is Tier 1 ÷ exposure | — | differs | B | |
| S-R37 | Solvency ratio [#33] | ASM ÷ RSM | IRDAI (Assets, Liabilities and Solvency Margin of Life Insurance Business) Regs 2016 https://irdai.gov.in/document-detail?documentId=604980 (Y) | "ratio of the amount of Available Solvency Margin to … Required Solvency Margin"; control level "150 %" | exact | A | now under IRDAI AFI Regs 2024 and Master Circular IRDAI/ACTL/CIR/MISC/80/05/2024 (17-05-2024, Y) |
| S-R38 | Claims ratio [#42] | incurred claims ÷ earned premium | IRDAI Master Circular 17-05-2024, Annex III(b) item 8, Annex XIII (Y) | net incurred claims ÷ net earned premium | exact | A | |
| S-R39 | Combined ratio [#39] | (claims + expenses) ÷ earned premium | same circular, Annex III(b) item 10 (Y, label only); IRDAI definition (N) | net commission ratio + expense ratio (on **written** premium) + net incurred claims ratio | differs | A (label) | mixed denominators in the official form |
| S-R40 | Premium growth [#35] | — | IRDAI circular Annex III(b) item 1, gross direct premium growth (Y) | — | compatible | A (general insurance) / B (life) | |
| S-R41 | VNB margin [#55]; APE growth [#56] | VNB ÷ APE | Institute of Actuaries of India APS 10 v1.02 (28-03-2015) https://www.actuariesindia.org/sites/default/files/inline-files/APS_10_modification_ver1_02_28_03_2015_0.pdf (Y) | margin = VNB ÷ "an appropriate measure of the new business premium volumes … explicitly disclosed" | compatible | A (VNB) / B (APE) | the denominator is per insurer |
| S-R42 | Persistency [#57] | — | IRDAI circular Annex III(a) item 19 (Y) | 13th to 61st month; premium or policy-count basis | compatible | A | the duration and basis must be stated |
| S-R43 | Occupancy [#28] | utilisation | hospitals: Apollo Q4FY25 earnings update https://www.apollohospitals.com/sites/default/files/2025-05/ahel-q4fy25-earnings-update_1.pdf (Y); airlines: MoCA load factor page (403); hotels: IHCL (N) | — | compatible (hospitals) | B | for airlines, "passenger load factor" is the right label |
| S-R44 | RevPAR [#60] | — | IHCL annual report (N; over the size limit) | occupancy × ARR | compatible | B | |
| S-R45 | Revenue per bed [#61] | — | Apollo Q4FY25 (Y): ARPOB net of fee-for-service doctors | — | differs | B | Apollo moved to revenue per patient in Q1FY26 (N) |
| S-R46 | Sales bookings [#58]; collections [#59] | — | company KPIs (Godrej Properties, N) | — | none | B | RERA definitions not checked |

## 2. Band thresholds

| ID | Threshold (page: good / fair) | Official anchor | What it says | Class | Note |
|---|---|---|---|---|---|
| S-T01 | Banks: Net NPA ≤ 0.7% / ≤ 1.5% | RBI PCA for scheduled commercial banks, RBI/2021-22/118, 02-11-2021 https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12186 (Y) **✔**; RBI FSR Dec 2025 https://www.rbi.org.in/Scripts/PublicationReportDetails.aspx?UrlPage=&ID=1314 (Y) | risk threshold 1 at NNPA ≥ 6.0% and < 9.0%; 2 at 9–12%; 3 at ≥ 12% ✔. FSR: system NNPA 0.5% | B | the page's bands are peer-type benchmarks, about 4× stricter than the regulatory trigger |
| S-T02 | Banks: Gross NPA ≤ 2% / ≤ 4% | no GNPA trigger; FSR Dec 2025 system GNPA 2.2% (Y) | — | B | "good" sits at about today's system average |
| S-T03 | Banks: ROA, ROE, P/B | none | — | B | |
| S-T04 | (not on page) bank CRAR, CET1, leverage | PCA (Y): breach in bps below minimum + CCB; Basel III minimums (N) | — | D | possible hard floors |
| S-T05 | NBFCs: ROA, ROE, GNPA, P/B, loan/AUM growth | PCA for NBFCs RBI/2021-22/139, 14-12-2021 https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12208&Mode=0 (Y) | CRAR < 15%, Tier 1 < 10%, NNPA > 6%; HFCs excluded | B | the page uses GNPA, not NNPA |
| S-T06 | Insurance: ROE, P/B, profit growth | none; solvency control level 150% (S-R37) | — | B | the page has no solvency band |
| S-T07 | Interest coverage (Metals ≥ 6/3; Power ≥ 3/2) | none for ICR. ICAI study text "DSCR of 1.5 to 2 is satisfactory" (Y) | educational, and about DSCR | B | |
| S-T08 | Debt/equity (real estate ≤ 0.5/1.0) | none | — | B | |
| S-T09 | Net debt/EBITDA (13 bands) | none | — | B | |
| S-T10 | ROCE, margins, growth, FCF/profit, margin stability, R&D, order book, volume, asset turnover bands | none (disclosure is required, but no level is ever set) | — | B | |
| S-T11 | Capacity utilisation (cement ≥ 75/65; chemicals and vehicles ≥ 80/65) | none; company figures only | — | B | |
| S-T12 | Occupancy (hospitals and hotels ≥ 70/60; airlines ≥ 85/80) | none; Apollo bed occupancy 67% Q4FY25 (Y) | — | B | for airlines, read it as load factor |
| S-T13 | All valuation bands (P/E, P/B, EV/EBITDA, dividend yield) | **none**: no Indian regulator or standard setter defines a "good" valuation level | — | B | confirmed |

## 3. Classification source (used in P5)

**NSE Indices, industry classification guideline, July 2023** (read in full by the agent; the niftyindices web page
timed out):
- four levels: 12 macro-economic sectors, 22 sectors, 59 industries, 197 basic industries;
- **basis is revenue** ("as revenues are more stable than the profits");
- a company goes to the segment with **more than 50% of revenue**;
- "Diversified" applies when no segment exceeds 50% and two or more each reach at least 20%, or when no segment
  exceeds 20%;
- the source is the audited consolidated annual report, reviewed every year;
- the app's active stocks use 188 named basic industries (names not matched one by one to the 197).

## 4. Pages that could not be accessed

- **MCA Schedule III notification PDF:** 403. ICAI's reproduction was used instead.
- **ICAI Guidance Note on Div II, Jan 2022 edition (ratio formulas):** not online. Only the 2019 edition, which
  predates the ratio clause, was found.
- **RBI:**
  - Master Direction on Financial Statements, Annex III (business ratios, PCR, CASA): captcha;
  - Basel III Master Direction page: empty;
  - Trend & Progress PDF: returned HTML;
  - PCR 70% (2009–10): search snippets only.
- **Company sites:** HDFC Life deck, ICICI Lombard deck and the civilaviation.gov.in load-factor page returned 403;
  IHCL 2022-23 annual report is over the size limit.
- **Others:** CEA thermal review 404; new.irdai.gov.in DNS failure.
- **Not found at all:** DGCA's passenger load factor definition, CEA's PLF formula, and the text of IRDAI's combined
  ratio / NL-20 formula.

## 5. What this means for the build

1. **Definitions:** adopt the A definitions with their source refs in the ratio registry. Mark the B definitions as
   "reference framework (Mindful Finance, 23 Dec 2026)".
2. **Margins:** "Operating margin = EBITDA ÷ revenue" (S-R06) must not be shown as "operating margin". Use
   "Reported OPM (Screener)" or "EBITDA margin (verified)" explicitly.
3. **Band thresholds** are all class B. If the 25 band frameworks are used, show them as "reference band (not a
   regulatory standard)".
4. **Official floors as flags** (bank PCA, NBFC PCA, insurer solvency 150%) are decision D-SC-4. They are a separate
   question from the bands: they would flag regulatory stress, not quality.
5. **Credit ratings** were consulted only as method references and play no part (your rule).
