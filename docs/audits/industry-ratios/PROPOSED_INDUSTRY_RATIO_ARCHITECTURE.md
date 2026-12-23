# Proposed industry ratio architecture (P7)

Proposal only (class D). The design keeps every existing score, weight, threshold and decision unchanged until you
decide otherwise. It adds a **context layer** beside the 34 sector frameworks; it does not rewrite them.

## 1. Principles (from the page, the brief and your standing rules)

1. **Business model before industry.** The order is curated, then provisional, then review. NSE's taxonomy stays the
   industry source.
2. **Like for like.** Same business model, basis, FY end, complete FY and provider. Never the broad sector.
3. **Two evaluation modes, never mixed in one framework:**
   - `peer_context`: higher, lower or context relative to peers. No score and no good/fair chip.
   - `reference_band`: good/fair thresholds, used only for the 25 band frameworks, each with its source class.
4. **Definitions are data.** Each ratio has one id, one formula, a basis and a period rule. Synonyms are merged
   (PG-3). Provider values (Reported ROCE, OPM) are separate ids from calculated ones.
5. **Missing is missing.** No substitution (EBIT for EBITDA, OPM for EBITDA, standalone for consolidated), no
   estimation, no zero.
6. **Valuation is separate context.** Credit ratings never feed anything (your rule).
7. **Versioned.** Every output carries `registry_version`, `framework_id` and `classification_id`.

## 2. Components

```
                ┌─────────────────────────┐      ┌──────────────────────────────┐
 NSE taxonomy → │ Classification service  │ ───→ │ company_business_model       │ (new table)
 BRSR / Ind AS  │ (rules + review queue)  │      │ ISIN, primary, secondary,    │
 108 / curated  └─────────────────────────┘      │ status, evidence, approved_* │
                                                 └──────────────┬───────────────┘
 ratio_registry (data file, versioned) ─────┐                   │
 framework_registry (82 frameworks, data) ──┤                   ▼
                                            ├──→ Ratio calculator ──→ Peer context engine ──→ API ──→ UI / report
 fa_metric_data_points (Screener, filings) ─┘     (per basis, per FY)  (n-gated statistics)
```

| Component | Where it would live (reusing existing code) | Notes |
|---|---|---|
| `ratio_registry` | Extend `backend/app/fundamental/metrics/registry.py`. It holds 174 metric definitions. Its header says nothing reads it, but that is out of date: the screening engine (`screening/engine.py:36`), the MCP server (`mcp/server.py:27`) and `sectors/base.py:167` do. New fields must be additive. A data file such as `ratio_registry.yaml` is loaded at start-up. | Fields: id, label, synonyms, formula (inputs), unit, direction (`higher`, `lower`, `context`), period (`fy`, `ttm`, `current`), basis rule, provider, edge rules (denominator ≤ 0 means not rated), source class and source ref |
| `framework_registry` | New data file seeded from `appendix/framework_catalogue.json` (82 frameworks), with ratio labels resolved to registry ids | Fields: id, type (`business_model`, `industry_band`, `review`), first-level ids, supporting ids, valuation ids, misleading notes, bands for band frameworks only (with a source class), version |
| Classification service | New module beside `backend/app/fundamental/sectors/classification_map.py` | It adds a business-model layer and does not replace `get_framework()`. The basic-industry route (BUSINESS_MODEL_CLASSIFICATION_AUDIT §3) gives PROVISIONAL; BRSR and segments give candidates; approvals give CURATED |
| `company_business_model` table | New migration | ISIN key; history kept (valid_from, valid_to); audit table, as in the tradebook review (`pf_event_audit` pattern) |
| Ratio calculator | New, pure functions over `metric_store` reads | Per company: per basis, per complete FY, with no consolidated-first pooling. It reuses the `metric_store` reads but **does not change its consolidated default for other callers** |
| Peer context engine | Generalise `backend/app/fundamental/framework/peer_stats.py`: same quantile method (`statistics.quantiles`, inclusive) | Peers = same model, basis and FY. n gates: 4 for a median, 10 for quartiles, 20 for P10/P90. PROVISIONAL gives descriptive statistics only. A cache as today (24 h) |
| Evidence object | A response field on every ratio | `{value, unit, period, basis, provider, source_ref, class, n, peers_basis, status, reason_if_missing}` |
| API | `GET /api/companies/{id}/business-model-context`; `GET /api/frameworks` (the reference page); review-queue routes | Read-only except the review approval |

## 3. How it fits beside the existing scores

| Existing | Change in this design |
|---|---|
| 34 sector frameworks with fixed thresholds and weights (`sectors/*.py`, `base.py` `compute_sector_score`) | **None.** The sector score, Fundamental Score, quality, convergence and decision engine are unchanged |
| `peer_stats.py` industry quartiles (display only) | Kept until the new engine is proven. Then it is either replaced, or the mixed-basis and 2-year-staleness rules are fixed (decision D-PE-2) |
| `pipeline/peer_selection.py` (peers for the full analysis; reaches the broad sector) | A business-model tier comes first. Removing the sector fallback is decision D-PE-1 (your like-for-like rule says never the sector) |
| LLM prompts that receive sector metrics | Unchanged at first. Later they would receive the evidence object, read-only (never re-scored by a model) |

**Decision D-AR-1:** should business-model context ever feed a score? The page says no (evidence, not fixed scores).
The recommendation is **no**: keep it as context, as with `peer_stats` and credit ratings.

## 4. Data needed (see the gap analysis for counts)

| Need | Source (NSE first, then filings) | Status |
|---|---|---|
| Current liabilities (for average-capital ROCE) | NSE XBRL financial results / annual-report XBRL; or the Screener balance-sheet schedule | not in the ledger |
| Verified reported EBITDA | quarterly results XBRL or the company's own results; never Screener operating profit relabelled | not in the ledger |
| R&D expense | annual report | not in the ledger |
| Order book, capacity utilisation, occupancy, ARPOB, RevPAR, bookings, collections | annual-report and quarterly ingestion areas (exist for some sectors) | coverage 0–30 companies |
| Lender ratios (GNPA, NNPA, NIM, CASA, CRAR) | bank disclosures, RBI-defined (Basel III Pillar 3) | 10–52 companies |
| Insurer ratios (solvency, persistency, VNB, combined ratio) | IRDAI public disclosure forms, company disclosures | none |
| Business activity mix | BRSR Section A (top 1,000), Ind AS 108 segments | BRSR is already read for the value chain |

No new paid calls are needed. If any extraction would use Claude, it needs your approval with the calls, tokens and
cost (standing rule); Gemini stays the reader for company KPIs (`app/config.py:143`).

## 5. Versioning and change control

- `registry_version` (semver) changes on any edit to a definition or band. The changelog sits next to the data
  file.
- The framework catalogue records where it came from (this page, 23 Dec 2026). Later changes to the page are
  re-parsed and diffed, never applied silently.
- Each classification change is audited (who, when, evidence).
