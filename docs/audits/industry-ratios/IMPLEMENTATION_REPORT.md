# Implementation report: industry ratios (phases I0–I9)

23 Dec 2026. Nothing is committed. No paid API call was made. No stored production figure was changed; production gained
two new, empty tables (migration 0090, reversible).

## I0: lender and insurer visibility

Approved with limits: no change to scores, weights, thresholds, peer selection, ingestion or classification.

| # | Change | File |
|---|---|---|
| 1 | Bank, NBFC and insurer metrics show on the Sector tab. The tags `bank`, `nbfc` and `insurance` name a whole framework; they were being compared with NSE names such as "Private Sector Bank" | `sectors/base.py` `key_metrics_for` |
| 2 | The Sector tab's red flags are checked against the same values as the risk list, stored filing figures included | `sectors/base.py` `metrics_with_ledger` (new, shared by `identify_risks`); `orchestrator.py` `_task_sector_finish` |
| 3 | HIGH flags are red, MEDIUM amber, LOW neutral, as on the Risks tab | `SectorSection.tsx` |
| 4 | The bank AI prompt gets the bank's figures, and no longer says CASA and PCR are "not yet ingested" | `orchestrator.py` `_run_ai_analysis` |

**Proof that scores did not move**

| Check | Result |
|---|---|
| Sector stage, scorer and peer table on 63 companies in 24 frameworks, old code against new | scores, sector scores, scored metrics, risks, general peer figures: all identical |
| Full pipeline replayed on recorded sources, network blocked, 5 companies | overall scores identical (HDFCBANK 67.4, INFY 75.2, MARUTI 68.1, HINDUNILVR 71.4, PTCIL 54.8); framework scores, metrics, risks and ratings identical |
| 54 non-lenders | key metrics identical; no flag lost; two gained (GPTHEALTH, SUZLON) |
| 9 lenders and insurers | 0 metrics before; 13, 19 or 20 after |

**AI prompt, tested separately.** Only the three banks' prompts changed. Before, the bank prompt carried
`"key_metrics": {}`: no figures at all. HDFCBANK now gets 16, and the three missing ones are named. No model was called, so the
effect on wording has not been seen; a bank's AI text will differ after its next analysis.

**Existing analyses keep their old Sector tab until they are run again.** In production that is HDFCBANK, BAJFINANCE and
MUTHOOTFIN, plus the missing flag on GPTHEALTH.

Screenshots: [before](screenshots/i0-before/) and [after](screenshots/i0-after/), 11 companies, dark, two also in light.

## Data faults found while checking I0

Showing hidden figures exposed wrong ones. `sectors/plausibility.py` now withholds a stored figure that cannot be right. Nothing
is deleted and no replacement is chosen. Of 178 stored lender and order-book figures it withholds four:

| Company | Stored | Why |
|---|---|---|
| SUZLON | order book ₹6.1 Cr | almost certainly 6.1 GW; it raised a false HIGH "Low Order Book" |
| RBLBANK | NIM 33.3% | impossible |
| RBLBANK | gross NPA 13.42% (OCR) | Screener has 1.30% for the same quarter |
| ARMANFIN | NIM 47.9% | impossible |

**Still open:** INDUSINDBK has two NIMs for one quarter, 5.05% (presentation, shown) and 3.35% (entered by hand). Both are
possible, so neither is withheld.

## I1–I4: definitions, frameworks, business models, peers

- **Ratio registry** (`ratios/registry.yaml`): one definition for each of the reference page's 66 labels, with direction, provider
  and source class. `ratios/calculator.py` works on one accounting basis and one complete fiscal year at a time, never shortens a
  window, and gives a reason whenever there is no figure.
- **82 frameworks as data** (`ratios/frameworks.json`), and a reference page: Assumptions › Ratios by industry.
- **Business models** (`ratios/classification.py`, migration 0090): approved by a person, provisional from the NSE industry, or
  awaiting review. On the bench: 1,266 provisional, 521 awaiting review, 0 approved. Every decision is audited and can be undone.
  **None was approved for you**, including the page's 38 examples.
- **Peer comparison** (`ratios/context.py`), as a card on the Sector tab: same model, basis and year; a median needs 4 peers,
  quartiles 10, and a position 10 plus an approved model. Context ratios and valuation are never ranked. Display only.

Maruti's figures were worked out by hand from the raw filing and match: EBITDA margin 11.70%, ROCE on average capital 13.76%, net
debt ÷ EBITDA −0.79, cash flow ÷ EBITDA 0.89.

## I5: peer corrections (these change existing outputs)

| Change | Effect |
|---|---|
| Framework valuation compares within the industry, never the broad sector | valuation score changes for 29 of 2,624 stocks (median 3.7 points, largest 11.2); 11 change their label or lose it |
| Peer selection has no broad-sector step | one listing, a dummy |
| Industry quartiles (Peers tab, chart panel) use one basis, one fiscal year and one closing price for P/E | group sizes and medians change; display only |

The 11: ARIS, CMLL, ELITECON, EVERESTIND, GLASSWALL, GODAVARIB, GODFRYPHLP, ITC, NTCIND, POCL, STLTECH. Five of them now have too few
industry peers for a valuation score. The framework's decisions read this label. Stored values change at the next scoring run. The main
overall score does not use it.

**Not changed:** the "closest business" step in peer selection still reaches outside the industry. It is what gives a hospital
operator other hospitals, but for a few single-company industries its matches are weak (DECNGOLD, KERNEX, GMRAIRPORT).

## I6: more data, without new downloads

The audit said several inputs were not stored. They were, in the deep report's store, read from companies' own NSE filings:
current liabilities, cash and borrowings (about 325–374 companies), and solvency, combined and claims ratios, premiums and bank NPAs
(6–16 each). They now supply ROCE on average capital, EBITDA margin, net debt ÷ EBITDA, cash flow ÷ EBITDA, EV ÷ EBITDA and the insurers'
Sector tab. Screener's ROCE stays the app's ROCE.

Two traps are handled: banks file a zero for consolidated NPA, and one insurer files solvency 100 times too small.

**Still without a source:** VNB margin, APE, persistency, R&D, deposits and loan growth. Capacity utilisation and hotel figures
cover very few companies.

## I7–I9

- **I7:** the 25 frameworks' bands show beside the app's own thresholds and are labelled as not regulatory. The app's thresholds are
  unchanged.
- **I8: not done.** It would change how the app scores, which is a choice, not a fault (decisions D-SC-1 and D-SC-2).
- **I9:** the NBFC and insurer prompts now get the ratios they tell the model to focus on. Non-financial prompts are unchanged.

## Corrections to the audit

| Audit said | In fact |
|---|---|
| The decision engine compares across the broad sector (F-04) | It ranks within the basic industry or industry |
| Insurer ratios have no source (F-03) | Four of them were stored from NSE filings |
| ROCE on average capital cannot be computed (PV-1) | It can, for about 336 companies |

## Tests

| Suite | Result |
|---|---|
| Backend | 2,241 passed, 2 failed, 1 skipped. Both failures were there before: the PDF export template is older than the frontend, and one test reads a live bond list |
| Frontend | 114 of 115 passed. The one failure (a date label in the drawing tests) was there before. Type check clean |
| Migration 0090 | up, down and up again on the bench, then production; row counts identical |
| Browser | 12 screens, dark and light, no page errors; approve and undo through the real page |

New tests: `test_sector_visibility.py`, `test_ledger_plausibility.py`, `test_ratio_registry.py`, `test_ratio_context.py`,
`sector-section.test.ts`, `business-model.test.ts`.

**To undo:** revert the working-tree changes; `alembic downgrade 0089` removes the two tables.
