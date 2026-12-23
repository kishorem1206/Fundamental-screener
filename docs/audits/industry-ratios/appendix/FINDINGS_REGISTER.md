# Findings register

The central register for the industry-ratio audit, 23 Dec 2026. Each row gives the finding ID, phase, severity,
evidence, class and the document that discusses it.
- **Severity:** High means it changes what a user sees or a score today, or blocks the design. Medium means it
  produces wrong comparisons. Low means it is a consistency issue.
- **Class:** A source-backed, B reference framework, C app-specific, D proposed.

## Reference page (P1)

| ID | Sev. | Finding | Evidence | Class | Doc |
|---|---|---|---|---|---|
| PG-1 | Medium | Two ROCE definitions plus provider ROCE | ratio_dictionary #1, #8, #19 | B | INVENTORY §4 |
| PG-2 | High | Band "Operating margin" = EBITDA ÷ revenue, while the business-model rule keeps OPM, EBIT and EBITDA separate; official usage ≈ EBIT (S-R06) | 17 band uses (16 first-level) | B | INVENTORY §4, SOURCES S-R06 |
| PG-3 | Low | Synonym labels (order book, R&D, WC days, debtor days, asset turnover) | ratio_dictionary | B | INVENTORY §4 |
| PG-4 | Low | CCC has 12 definition texts (same formula plus caveats) | #6 | B | INVENTORY §4 |
| PG-5 | Medium | Business-model and band frameworks overlap for 11 industries; the precedence is only implied | page rule 5 | B | INVENTORY §4 |
| PG-6 | Low | Example HITACHIEN is not an NSE symbol (POWERINDIA) | `stocks` | — | INVENTORY §4, P5 CL-7 |
| PG-7 | Low | Unrated supporting rows not labelled context | catalogue | B | INVENTORY §4 |
| PG-8 | Medium | "P/E (normalised)" has no method | 17 uses | B | INVENTORY §4 |
| PG-9 | Low | Lender ROA is a 5-yr average inside a single-period-looking band | Banks, NBFCs | B | INVENTORY §4 |
| PG-10 | High | The page cites no sources; no band threshold has an official anchor | P4 | B | SOURCES |

## Existing app (P2)

| ID | Sev. | Finding | Evidence | Class | Doc |
|---|---|---|---|---|---|
| F-01 | High | All 52 lender and insurer metrics are hidden on the Sector tab, in the peer columns and in the bank prompt (tag ≠ NSE basic industry) | `sectors/base.py:144`, `banking.py:57`, `orchestrator.py:1186` (re-checked) | C | EXISTING §8 |
| F-02 | High | In any framework, ledger-backed red flags never trigger in the Sector tab's flag list; the separate `sector_risks` list does merge the ledger | `orchestrator.py:1180`, `:1232-1234`, `base.py:270-276` (re-checked) | C | EXISTING §8 |
| F-03 | High | The insurance framework reads no insurer data, though NSE filings in the BIE store hold solvency, combined, claims and premium figures | `bie/derive.py:156`; 0 ledger keys | C | EXISTING §5 |
| F-04 | Medium | Peer paths reach the broad sector or the whole universe | `peer_selection.py:117-126`; `framework/engine.py:44-51` (`decisions.py` withdrawn: it ranks within the industry) | C | EXISTING §4 |
| F-05 | Medium | `peer_stats` mixes bases, allows figures up to 730 days old, mixes TTM and FY | `peer_stats.py:51`, `:64`, `:86`, `:182` | C | EXISTING §4, P6 §2 |
| F-06 | Medium | `working_capital_days`, `net_debt_to_equity` and `ocf_to_ebitda` are weighted but never computed | `calculations/engine.py:996-1206` | C | EXISTING §5 |
| F-07 | Medium | `metric_store`: "TTM" wins the string `max()`; no staleness check; default basis contradicts itself | `metric_store.py:61`, `:230`, `:247-340`, `:338` | C | EXISTING §5 |
| F-08 | Medium | Insurers scored with the NBFC scorers | `scoring.py:769` | C | EXISTING §8 |
| F-09 | Medium | Quarterly KPIs are ingested after the sector stage (one-run lag) | `full_analysis_tasks.py:53-67`, `:93-97` | C | EXISTING §8 |
| F-10 | Low | HIGH red flags render yellow (the UI checks only CRITICAL) | `SectorSection.tsx:132-139` (re-checked) | C | EXISTING §6 |
| F-11 | Low | Two hand-kept weight tables | `scoring.py:323`; class `SECTOR_WEIGHTS` | C | EXISTING §6 |
| F-12 | Low | CAGR windows shorten silently | `pnl_engine.py:83-91` | C | EXISTING §5 |
| F-13 | Low | ROE (4), interest coverage (2) and P/E (2) definitions differ across paths | EXISTING §5 | C | EXISTING §5 |
| F-14 | Low | Generic has no thresholds (16 industries); Capital Markets and AMC spec sections not built | `generic.py:10-19` | C | EXISTING §2 |
| F-15 | Low | Framework design mismatches (renewables and PLF, ports and order book, airports and airline KPIs, gold loans with no LTV) | agent §1.4 | C | EXISTING §8 |
| F-16 | Low | Docstring minimum 4, constant 2 | `peer_selection.py:40`, `:82` | C | EXISTING §8 |
| F-17 | Medium | The sector score is computed but not in `overall` and not shown; the status chips are shown | `orchestrator.py:1244`, `:1411` (re-checked) | C | EXISTING §8 |
| F-18 | Medium | P&L peer percentiles move `overall` (±10 on profitability) | `pl_intelligence/scoring.py:65`; `score_refinement.py:33`; `orchestrator.py:1758-1792` | C | EXISTING §4 |
| F-19 | Low | Neutral metrics (P/E, P/B) ranked as higher-is-better in peer percentiles | `orchestrator.py:2160-2175` (re-checked) | C | EXISTING §4 |
| F-20 | Medium | Provider mixing within one analysis: asset turnover, ROA and cash-flow ratios from yfinance; margins and ROE from Screener | `screener_metrics_override.py:44-71` | C | EXISTING §5 |
| F-21 | Medium | NBFC and insurer prompts name metrics whose values are not sent | `orchestrator.py:2451-2462`, `:2538-2546` | C | EXISTING §7 |

## Gaps (P3)

G-01 to G-13 are as listed in INDUSTRY_RATIO_GAP_ANALYSIS §2. **G-01 (evaluation mode) is High**; G-02, G-03, G-05, G-07
and G-08 are Medium; the rest are Low.

## Classification (P5)

| ID | Sev. | Finding | Evidence | Doc |
|---|---|---|---|---|
| CL-1 | High | EMS is spread across 5 basic industries | 8 examples | P5 §2 |
| CL-2 | High | Aerospace & Defense mixes 4 defence models and EMS; GRSE sits apart from the other shipyards | 9 examples | P5 §2 |
| CL-3 | Medium | General Insurance holds the general, health and reinsurance models (6 stocks) | 6 examples | P5 §2 |
| CL-4 | High | Pharmaceuticals (130) holds API, formulations and CDMO | 4 examples | P5 §2 |
| CL-5 | Medium | No semiconductor basic industry; most models have US examples only | 2 examples | P5 §2 |
| CL-6 | Medium | Heavy Electrical Equipment mixes power equipment and wind turbines | 5 examples | P5 §2 |
| CL-7 | Low | Curated maps must key on ISIN | PG-6 | P5 §2 |
| CL-8 | Medium | Catch-all basic industries (about 240 stocks) | `stocks` | P5 §2 |
| CL-9 | Low | 10 stocks with no basic industry (9 null, 1 blank) | `stocks` | P5 §2 |
| CL-10 | — | 35 of 55 models have a clean provisional route; 20 do not | P5 §3 | P5 §2 |

## Calculation and peers (P6)

| ID | Sev. | Finding | Evidence | Doc |
|---|---|---|---|---|
| PV-1 | Medium | The page's average-capital ROCE is not computable from the ledger; it is from NSE filings in the BIE store, for about 336 companies (corrected 23 Dec) | ledger keys | P6 §1 |
| PV-2 | — | Screener ROCE ≈ EBIT (incl. other income) ÷ average (net worth + borrowings): 53% within 0.5 points | 1,878 companies | P6 §1 |
| PV-3 | Medium | OPM is operating profit ÷ sales (94%); OPM − EBIT margin median 3.0 points | 1,878 companies | P6 §1 |
| PV-4 | Medium | 167 companies have consolidated data older than standalone; 394 have no consolidated data | ledger | P6 §2 |
| PV-5 | Low | 25 companies have a non-March FY end; FY-end is never matched | ledger | P6 §2 |
| PV-6 | — | Peer sizes per model under the 4/10/20 rule | P5 §3 | P6 §5 |

## Sources (P4)

S-R01 to S-R46 (S-R27 split into a and b) and S-T01 to S-T13 are as in SOURCE_VERIFICATION_REGISTER. The key points:
- **S-T01:** the RBI PCA NNPA trigger is ≥ 6% (re-checked), against the page's 1.5% "fair";
- **S-R37:** IRDAI solvency control level 150%;
- **S-R06:** official usage of operating margin differs from the page's EBITDA definition;
- **S-T13:** no official valuation bands.

## Decisions needed (D)

| ID | Decision | Recommendation |
|---|---|---|
| D-CL-1 | Rule for the primary business model | NSE's own rule: segment > 50% of revenue; else Diversified, which goes to REVIEW |
| D-CL-2 | Secondary model threshold | ≥ 20% of revenue; shown only |
| D-CL-3 | First curated batch | the page's 38 Indian examples, keyed by ISIN, each approved by you |
| D-CL-4 | REVIEW for the 9 split groups, catch-alls and blanks | yes |
| D-AR-1 | Should business-model context feed any score? | no (context only, as the page says) |
| D-PE-1 | Remove broad-sector and whole-universe peer fallbacks | yes (your like-for-like rule); after a before/after review |
| D-PE-2 | `peer_stats`: per basis, same FY, no TTM mixing | yes |
| D-SC-1 | Take WC days, receivable days and CCC out of sector scores | your call; the page treats them as context |
| D-SC-2 | Move valuation out of sector scores | your call |
| D-SC-3 | 25 band frameworks: keep the app's thresholds, adopt the page's, or show both | show both, labelled class B, until you choose |
| D-SC-4 | Regulatory floors as flags (bank and NBFC PCA, insurer solvency 150%) | yes, as flags only, not scores |
| D-RA-1 | P/E (normalised): define a one-off method or don't adopt | don't adopt; keep reported P/E labelled |
| D-RA-2 | EBITDA: source (verified results or XBRL) and basis (pre or post Ind AS 116) | verified from NSE results, post Ind AS 116, stated |
| D-RA-3 | Ingest current liabilities for average-capital ROCE | optional; Reported ROCE (Screener) stays first-level |
| D-RM-1 | First phase | I0 (defect fixes, display only) |
