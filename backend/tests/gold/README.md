# Gold sets: authoritative values for the Claude migration gates

These files hold values read by hand from the companies' own filings. Extraction migrated to Claude
in Phase 1 (annual report areas, quarterly KPIs, company KPIs) is gated against them. GPT-OSS or
Gemini output is never used as ground truth here.

**Only entries marked `verified: true` count.** Every entry started as a candidate drafted from the PDF
text (`verified: false`). On 2026-12-05 the user asked for every value to be made exactly factual, and each
entry was then checked mechanically (its `checks` say against what, `verified_by` says how):
- the value (or each component of a derived value) is printed on the cited page of the document;
- for FY2026 statement figures, it matches NSE's results XBRL for the same company, basis and year exactly,
  or the difference is reconciled to the rupee in `checks.nse_xbrl` (a filing line defined differently from
  the XBRL element, e.g. a bank's "provisions and contingencies" including tax);
- where Screener carries the field, Screener's value is recorded in `checks.screener`, with the reason when
  it differs. Screener follows its own definitions (exceptional items in other income, lease liabilities in
  borrowings, netted totals), so the filing figure is the factual `value` and Screener's is kept alongside.
A person reading the page is still the final word: set `verified: false` on anything you disagree with.

## Entry fields

| key | meaning |
|---|---|
| `field` | what the value is, in the filing's own words where possible |
| `value` | the number exactly as printed (negative for outflows shown in brackets) |
| `unit` | currency and scale as printed: `INR crore`, `INR million`, `%`, `count`, `USD million`, ... |
| `period` | `FY2026` = year ended 31 Mar 2026; `Q1FY2027` = quarter ended 30 Jun 2026; `2026-03-31` for a balance at a date |
| `statement` | `consolidated` or `standalone` (bank ratios such as GNPA/CAR are bank-level, i.e. standalone) |
| `source` | key into the file's `sources` map |
| `page` | page of the PDF file, counted from 1 (not the printed folio, which differs) |
| `critical` | revenue, PAT, total assets, equity, borrowings: every one must match on all five parts |
| `derived` | the value is a sum of printed lines, not printed itself (see `note`) |
| `verified` | `true` only after a person has checked it against the page |

## The gate (Phase 1e/1g)

An extracted value is correct only if all five parts match: value (exact after unit normalisation, or
within half of the last printed digit), unit and scale, period, consolidated/standalone, and source
document and page. Critical fields must all be correct, and the rest must be at least 95% correct.

Files:
- `financials/<SYMBOL>.yaml`: about 25 headline statement fields per stock (these come from Screener in the
  app, so they check Screener ingestion and the analysis, not the model extractors);
- `company_kpis/<SYMBOL>.yaml`: about 8 KPIs from an investor presentation or fact sheet;
- `extracted_fields/<SYMBOL>.yaml`: the fields the model extractors actually store (batch 1e-1 and 1e-2:
  bank ratios, CASA, PCR, CET1, raw-material and power costs, export/domestic revenue, R&D, sector volumes).
  `metric` is the ledger's metric key, so a stored row can be compared directly.

Source rule (user, 2026-12-05): **Screener first** where Screener carries the value; otherwise the company's
own documents (annual report, NSE results filing or data file, investor presentation), with the page.
`value: null` means the document does not state the figure, so no stored value is correct: these entries
catch invented or computed numbers.
