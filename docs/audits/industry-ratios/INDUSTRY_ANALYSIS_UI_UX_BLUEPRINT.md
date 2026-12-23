# Industry analysis UI/UX blueprint (P8)

Proposal only (class D). Nothing here is built.
- **Visual rules:** every colour comes from the existing theme tokens (`--text-primary`, `--text-secondary`,
  `--text-dim`, `--text-muted`, `--bg-card`, `--bg-input`, `--border-subtle`, `--accent-green`, `--accent-gold`,
  `--accent-yellow`, `--accent-red`, `--accent-sky`), with no hex. Layout uses the Daylight frame
  (`frontend/src/daylight/AppFrame` + `Slot`). Dark and light work through the tokens.
- **Today:** the Sector tab (`frontend/src/pages/full-analysis/tabs/SectorSection.tsx`, 156 lines) shows:
  - the sector name and description;
  - each key metric with a value and a status chip (EXCELLENT / GOOD / FAIR / POOR, lines 5–12) and a score bar
    (line 32);
  - the sector red flags.
- **What changes:** business-model frameworks change that card. The status chips (good/fair/poor) stay **only** for
  the 25 band frameworks.

## 1. Sector tab: business-model card (for a company with a CURATED or PROVISIONAL model)

```
┌ Business model ─────────────────────────────────────────────────────────────┐
│ High-value EMS                              [Curated ✓]  basis: Consolidated │
│ "Complex products, engineering, product mix and cash conversion matter."     │
│ NSE: <sector> › <industry> › <basic industry>    FY ending <date> · Screener │
│ Evidence: BRSR <year> (NIC <code>, <x>% of turnover) · approved <date>       │
├ First-level ratios ─────────────────────────────────────────────────────────┤
│ Ratio                               Company  Peer median  P25–P75  Position n│
│ Reported ROCE                          x%        x%        x–x%     upper  nn│
│ Reported OPM                           x%        x%        x–x%     mid    nn│
│ OCF ÷ reported operating profit        x         x         x–x      lower  nn│
│ Revenue growth, annual YoY             x%        x%        x–x%     upper  nn│
│ Asset turnover (average assets)        x         x         x–x      mid    nn│
│ EBITDA margin                       Not reported (no verified EBITDA)        │
├ Supporting ─────────────────────────────────────────────────────────────────┤
│ EBIT margin · Order book ÷ revenue                                           │
├ Context only (not ranked) ──────────────────────────────────────────────────┤
│ Reported working capital days · Cash conversion cycle                        │
│ "Compare the same operating cycle and company history."                      │
├ What can mislead ───────────────────────────────────────────────────────────┤
│ Generic OPM: never mix EBITDA and EBIT margins or use an unrelated threshold.│
├ Valuation context (separate, not quality) ──────────────────────────────────┤
│ EV / EBITDA                                                                  │
└──────────────────────────────────────────────────────────────────────────────┘
```

Every `x` and `<…>` is a placeholder. The ratios, tiers and quotes are the page's own for framework F02.

**Rules:**
- **Ranks:** no score and no good/fair chip. "Position" is a tercile word (lower / mid / upper) relative to peers. It
  shows only when n ≥ 10 and the status is CURATED. With 4 ≤ n < 10 only the median is shown; below 4 it reads
  "Too few comparable peers (n 3)".
- **Provisional models:** a PROVISIONAL status shows the median and range but **no Position column**, with a banner
  "Provisional model from NSE industry · descriptive only" (`--accent-sky`).
- **Missing values:** a missing value shows "Not reported", in `--text-muted`. It is never coloured as a fault.
- **Data notes:** each ratio name opens a popover with its definition, source, basis, period and class (A–D), plus
  "Reported ROCE: Screener, not recalculated".
- **Peer list:** the companies behind n are listed and expandable, each with its basis and FY. This makes like-for-like
  checkable.

## 2. Sector tab: band framework (25 industries; for example Banks)

Unchanged in spirit: a value, then Good / Fair / Below, shown against the stated thresholds. Additions:
- a label on every page threshold: "reference band, not a regulatory standard" (class B). An official floor, such as the
  RBI PCA trigger, would be a separate flag (D-SC-4);
- "What can mislead" (for example debt/equity for banks);
- supporting ratios with no band shown as context, with no chip.

## 3. REVIEW status

```
┌ Business model ─────────────────────────────────────────────────────────────┐
│ Pharmaceutical business mix awaiting review                                  │
│ "Branded formulations, APIs, generics and CDMO contracts do not share one    │
│  benchmark. Identify the business mix first."                                │
│ NSE: Healthcare › Pharmaceuticals & Biotechnology › Pharmaceuticals          │
│ Candidate models, with turnover share from BRSR: <model> (<x>%) · …          │
│ Reported figures only; no peer rating                                        │
└──────────────────────────────────────────────────────────────────────────────┘
```

## 4. Reference page "Ratios by industry" (under Learn or Settings)

- A search box and filter chips: All (82), Business-model (55), Bands (25), Review (2).
- One collapsible card per framework, holding the economics, ratios, definitions, comparison and misleading notes,
  with the source class shown beside each definition.
- "Companies in this model": counts by status (curated, provisional, review), with no list of names to act on.
  This follows your rule of no stock recommendations; names appear only as peers inside a company's own page.
- The registry version is shown in the footer (for example `ratio-registry v1 · 2027-01`).

## 5. Review queue (Settings › Classification review)

It follows the pattern of the tradebook review queue (`Reconciliation.tsx` cards):
- one card per company in REVIEW, showing:
  - the evidence (BRSR activity and % of turnover, Ind AS 108 segments, NSE basic industry);
  - the candidate models;
  - Approve as primary, Set secondary, Keep in review;
  - a note.
- Approving writes a CURATED record with `approved_by`, `approved_at` and the evidence, and recomputes that model's
  peer statistics.
- Bulk approval only for PROVISIONAL → CURATED, where the evidence agrees.

## 6. Other surfaces

- **Peers tab** (`PeerSection.tsx`): the default peer set becomes the business-model peers, with the basis and FY
  shown, and the existing quartile block from `peer_stats` relabelled with n and basis. There is no fallback to the
  broad sector.
- **Scores tab:** unchanged until you decide whether business-model context should feed any score (decision D-AR-1).
  If it never does, a line explains: "Business-model comparisons are context and do not change the score".
- **Editorial Report and PDF:** the same card in print style.
- **AI Assistant:** gets read-only access to the framework card's figures. It must quote them, never restate or
  rate them (the existing rule that computed scans are never reworded by a model).
