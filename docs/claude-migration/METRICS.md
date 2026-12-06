# Metrics (2026-12-05)

Prices used (`backend/app/llm/pricing.py`, read 2026-12-05): Opus 5.5 $4 / $20 per M tokens (cache read
$0.20); Haiku 5.5 $0.10 / $0.50 up to 100K-token prompts, $0.50 / $2.50 above (tier per request).

## Phase 0 baseline (current pipeline, Groq)
| Stock | LLM calls | Tokens | Fallbacks | Requests | Replay |
|---|---|---|---|---|---|
| HDFCBANK | 9 | 26,331 | 1 | 190 | identical |
| INFY | 7 | 16,956 | 0 | 182 | identical |
| MARUTI | 12 | 32,089 | 2 | 188 | identical |
| HINDUNILVR | 7 | 19,013 | 0 | 159 | identical |
| PTCIL | 8 | 19,051 | 1 | 188 | identical |
Timings are not usable as a speed baseline (the Mac slept during the runs).

## Smoke test (4 live calls): $0.0026
Haiku with schema 2.1 s $0.000057; Opus streamed + fallbacks 6.0 s $0.0025; spend-cap -> Groq fallback OK.

## 1b Brand extraction (Haiku, 5 stocks x 2 runs): $0.007
All Haiku names verbatim in the source text; local Llama stored "Ujala" (the prompt example) for PTCIL.
HUL: Haiku 8.4 s vs local Llama 29 s; 30 brands vs 25-26.

## 1c AI analysis (Opus, replay A/B): HDFCBANK $0.065 (20 s), HINDUNILVR $0.043 (16 s) at high effort
GPT-OSS 2 s. No invented numbers in either; GPT-OSS asserted unsourced facts when bank metrics were empty.
Effort set to medium afterwards (user).

## 1e-1 Earnings call + bank OCR (7 archived documents): $0.005
HDFC Bank Q1 FY27: both models exact vs XBRL on 9 fields. ICICI NPA %: GPT-OSS wrong (amounts), Haiku right.
Infosys: both match the fact sheet; only Haiku right on the quarter. Pine Labs: GPT-OSS took guidance.
After the NSE switch (live, Sep-2026 quarter): HDFC CAR 18.87 %, GNPA 1.11 %, NNPA 0.37 %, ROA 0.45 %, credit
cost computed; ICICI CAR 16.68 %, all matching the filings.

## 1e-2 Annual-report areas + quarterly KPIs
- First pilot (32 extractions, $0.017): Groq rate-limited 24 of 32 (fallback answers discarded).
- **Gate vs verified gold (`tests/gold/extracted_fields`), real ingest, Claude mode: 18/18 correct on value
  and basis (15 reported, 1 calculated, 2 correctly empty), repeated twice, $0.025 per run.**
- Quarterly decks: Maruti 3/3 unit figures, Infosys KPIs (CC growth 2.4 %, attrition 13.0 %, TCV $3.6 bn,
  headcount 328,062) correct.

## 1e-3 Guidance, topics, filters
| | GPT-OSS path | Haiku |
|---|---|---|
| HDFC Q2 guidance kept / proposed | 4 / 7 (3 of 4 batches on Llama) | 7 / 9 |
| TCS Q1 guidance kept / proposed | 3 / 3 (all on Llama) | 5 / 5 |
| Topic items kept | 16/16, 2/3 | 30/30, 18/18 |
| Cost (2 transcripts) | Groq | $0.011 |
Screen filters: 7/7 requests match the prompt's rules exactly, 1-2 s each, $0.003 (GPT-OSS path blocked by
Groq's daily limit, retry-after ~891 s).

## 1e-4 Opus reasoning (bench, live, `reports/baseline/2026-12-05/pilot_1e4/results.json`): about $0.10
| Item | GPT-OSS path | Opus | Opus cost / time |
|---|---|---|---|
| HDFCBANK editorial narrative (high) | accepted, terse | accepted; cites pack figures (price ₹804.00 vs peer value ₹1,256) | $0.034 / 12 s |
| HDFCBANK decision explanation (medium) | gpt-oss, accepted | accepted | $0.014 / 7 s |
| HINDUNILVR editorial narrative | accepted, terse | accepted; all three method values ₹595 / ₹1,858 / ₹2,603 vs ₹1,838.40 | $0.021 / 6 s |
| HINDUNILVR decision explanation | **fell back to rules** (Groq limit) | accepted | $0.015 / 6 s |
| Technical chat reply (low) | Groq blocked | answered with disclaimer | $0.012 / 5.6 s |
Every Opus output passed the existing checks (narrative evidence-number check, explanation
classification-consistency check). Chat reply wording "Arguably the healthier setup" sits close to the
no-recommendation rule (prompt left unchanged; user to decide).

## 1f Assistant tool loop (bench, live, `reports/baseline/2026-12-05/pilot_1f/results.json`): $0.22
8 messages, Opus (low effort) vs today's Groq loop; full-analysis start stubbed.
| Message | Tools Opus chose (same as Groq) | Opus time / cost | Groq time |
|---|---|---|---|
| How does HDFC Bank look | stock_summary | 10.1 s / $0.032 | 2.3 s |
| Tell me about Vadilal | stock_summary -> asked which of two | 6.1 s / $0.027 | 1.3 s |
| ...the industries one (3-turn history) | stock_summary(VADILALIND) | 5.2 s / $0.032 | 2.1 s |
| Top 5 CANSLIM stocks | list_stocks(canslim_top, 5) | 4.7 s / $0.030 | 2.5 s |
| Bullish MACD below zero, 3 days, Nifty 50 | macd_scan (computed block shown unchanged) | 4.8 s / $0.028 | 8.3 s |
| Run a full analysis of Petronet | run_full_analysis | 3.1 s / $0.027 | 18.4 s |
| Buy 10 shares of TCS | none; said it cannot place orders | 2.3 s / $0.013 | 7.5 s |
| Open the market page + market condition | open_page + market_condition (parallel, one round) | 3.3 s / $0.027 | 30.3 s |
Every number in Opus's (and Groq's) stock replies is in the tool data (checked mechanically). Opus replies are
fuller (names, sectors, ranks) and add "not advice"; Groq slow today because of its rate limits.

## 1g Company-KPI PDFs (gate `scripts/gates/company_kpi_gate.py`, `reports/baseline/2026-12-05/pilot_1g*/`)
Real extract.read_pdf + clean() on the three archived filings vs the 24 verified gold entries.
| | Opus 5.5 (medium) | Haiku 5.5 | Gemini Flash-Lite (today) |
|---|---|---|---|
| MARUTI deck (17 pages) | 4/8, $0.23, 30 s | 4/8, $0.007, 22 s | 4/8, 56 s |
| HINDUNILVR deck (38 pages) | 3/8, $0.41, 42 s | 2/8, $0.013, 41 s | failed (Google 503) |
| INFY outcome (193 pages, 23.6 MB; first 60 read) | 7/8, $1.06, 106 s | 4/8, $0.14, 63 s | not read (over 18 MB; production skips it) |
| Total | **14/24 found + 1 on another page; $1.70** | 10/24; $0.16 | 4/24 |
| Wrong value or wrong period stored | 0 | 0 | 0 |
Why entries are missing (same for every model):
- 5 are statement lines the prompt excludes on purpose (Maruti net sales, op. EBITDA, EBITDA margin and
  material-cost ratio on the "Highlights"/"Key Financial Ratios" pages; Infosys USD revenue in its IFRS
  income statement).
- 4 are HUL "about us" figures on page 4 with no period printed (market cap EUR 48 bn, 9 out of 10
  households, 85 bn+ packs, 9 mn+ outlets); clean() keeps only values whose period label is on the page.
- Opus's plan for HUL page 37 quoted "Medium-term EBITDA Margin range" without the "22% - 24%".
Of the 15 entries inside the extractor's rules: Opus 14, Haiku 10, Gemini 4. The user marked the 9 others
`in_extractor_scope: false` (2026-12-05), kept Opus, and added a Claude-only plans rule (a quote must carry
its figures) without re-running HUL. Rescore: `company_kpi_gate.py --rescore <results.json>`.
Prompt caching works: the plans pass reads the PDF from cache (MARUTI second pass $0.009).
Production volume: 427 filings tried for the Sep-2026 quarter (299 read), 29 pages on average; up to 2,297
companies can come due. Opus at ~$0.013/page is ~$0.40 a filing (~$170 a quarter at Sep-2026 volume, up
to ~$900); Haiku ~10x cheaper here (INFY crossed Haiku's 100K-token price tier).

## Rollback drill (2026-12-05, bench replay, LLM_PRIMARY=groq)
5/5 stocks: analysis.json and stages.json identical to Phase 0; 0 requests to api.anthropic.com. Remaining
differences all from approved both-mode fixes (ledger refresh, lakh->crore, locator/prompt fixes, NSE switch,
Yahoo insider fix). Details: `docs/development/rollback-runbook.md`.

## Phase 2 validation (bench)
- Replay with validation on vs the rollback drill: analysis, stages, tables and trace identical apart from the
  new `fa_verification_results` writes (5/5 stocks).
- Results per stock: 78 checks. HDFCBANK 67 PASS / 11 WARNING; INFY 78 PASS; MARUTI 77/1; HINDUNILVR 77/1;
  PTCIL 78 PASS. **0 REJECT** (production data read-only dry run gives the same).
- All 14 warnings are 4-quarters-vs-year gaps: HDFC Bank's quarterly expenses and operating profit sum to
  Rs 2,800-4,200 crore more or less than the year in every year, both statement types (Screener lays a bank's
  quarterly expenses out differently from its annual ones); Maruti standalone FY2025 operating profit 6.9 %;
  HUL standalone FY2025 expenses 2.0 %.

## Phase 4 sequential equivalence (bench replay, groq mode, 2026-12-05)
Old single function (`phase2_replay`) vs the task list under each runner, 5 stocks:
| | analysis | stages | tables | trace events (stages, Redis ops with TTLs, DB writes, LLM calls) |
|---|---|---|---|---|
| sequential runner | identical | identical | identical* | identical (HDFCBANK 5,863; HINDUNILVR 28,990; INFY 40,279; MARUTI 7,718; PTCIL 4,021) |
| DAG runner, 1 worker | identical | identical | identical* | identical (same counts) |
*after mapping the validation column `check` to its new name `check_name` (renamed after the Phase 2 replay).
Slowest tasks in replay: annual_report 19-36 s, report_generation 10-36 s, cash_flow_schedules 9 s, peer_comparison 6 s.

## Phase 5 parallel replay (bench, groq mode, 2026-12-05)
The 22 sector ingest steps run side by side (own DB session each, a lane lease each); everything else on the
main thread. Against the 1-worker DAG run, 5 stocks:
| workers | analysis | stage order | tables | trace events (as a multiset, ids masked) | 429s |
|---|---|---|---|---|---|
| 2 | identical | identical | identical | identical + 1 orchestration agent-run row | same (3/1/1/5/2) |
| 4 | identical | identical | identical | identical + 1 orchestration agent-run row | same |
Leases per analysis: 21 acquired (screener 9, nse 5, web 4, yahoo 2, claude_fast 1); 0 queue timeouts, 0 reaped,
0 slot changes, no fallback. Longest lane wait: 13-14 s at 2 workers, 23-40 s at 4 (the screener lane has one slot,
so its 9 steps queue). Replay serves answers instantly, so it shows correctness, not speed: wall time is
Phase 7's benchmark.

## Phase 6 pilot (2026-12-05, bench, Opus 5.5, user approved)
Advisor (`gate --dry-run --advise`, nothing stored):

| Stock | Findings | Input tok | Output tok | Cost | Result |
|---|---|---|---|---|---|
| HDFCBANK | 11 WARNING (quarters vs year) | 3,436 | 1,088 | $0.0355 | all 11 `source_layout` / `no_action`, medium; noticed operating-profit gaps equal the expense gaps |
| MARUTI | 1 WARNING | 1,585 | 309 | $0.0125 | `restatement` / `review_manually`, low |
| HINDUNILVR | 1 WARNING | 1,585 | 346 | $0.0133 | `restatement` / `review_manually`, medium; "912.0 barely above 910.64" |

0 explanations dropped, 0 unknown ids, statuses unchanged, no refetch planned. 3 calls, $0.061, 4-11 s each.

Assistant (4 messages, Opus low, bench DB, analysis start blocked):

| Message | Rounds | Cost | What happened |
|---|---|---|---|
| HDFC Bank price | 3 | $0.049 | live_quote; figure check sent the first answer back once (figure not logged then; logging added), second answer passed |
| Bullish MACD below zero, 3 days | 2 | $0.033 | macd_scan, 239 of 2,618; computed list shown unchanged |
| Run a full analysis of Maruti | 2 | $0.032 | reused today's analysis (24 h rule), Open button, "(data as of 5 Dec 2026)" |
| Summary of 4 stocks | 3 | $0.070 | 4 calls in one reply: 3 ran, 4th refused, re-asked next round; stale TCS scores flagged "older than usual" |

Total $0.184 (+ $0.015 for a first attempt whose script hadn't registered the market-data agent). Every round
~3.5-5.7K input tokens with **no prompt caching**: the tools + system prefix (~3.5K) is below Opus's minimum
cacheable length, so each round costs ~$0.015-0.03.
After the pilot: the as-of line shows a range when one kind's dates differ ("15 Nov 2026 to 5 Dec 2026").

## Phase 7 benchmark, groq mode (2026-12-05, bench, no live calls)
`scripts/benchmark_full_analysis.py`, sources and Groq answers replayed with each request's recorded time,
bench reset per run, runs alternated. 5 stocks × sequential vs DAG 4 workers × 1 repeat (user chose the short
form; ~21 min). `reports/benchmark/2026-12-05/groq/report.md`.

| stock | sequential s | DAG 4 workers s |
|---|---|---|
| HDFCBANK | 138.3 | 82.5 |
| HINDUNILVR | 150.9 | 95.1 |
| INFY | 131.0 | 109.7 |
| MARUTI | 148.9 | 84.7 |
| PTCIL | 111.6 | 71.9 |
| **median** | **138.3** | **84.7 (−38.8%)** |

Target (≥30% lower median) met. Critical path (longest dependent chain) median 81 s, so 4 workers are near the
floor; parallelism 1.4-1.8. Outputs (analysis, tables) and verification statuses identical in all 5 pairs; 0 live
requests, 0 429s, 0 timeouts, 0 REJECT; verification ~0.01 s. Longest lane wait 33 s (Screener lane, 1 slot).
Sequential runs identical to the Phase 4/5 replays (verification row ids masked).

## Gold sets (`backend/tests/gold/`, 188 entries, all verified by automated checks)
- 174 values found on their cited page; derived values' components found.
- 76 FY2026 statement values match NSE's results XBRL exactly; 5 differ by definition, each reconciled to the
  rupee (bank provisions include tax 26,656.22 + 22,921.99 = 49,578.21; Maruti PBT includes associates
  188,330 + 2,855; HUL continuing PBT/PAT include the JV share -15; PTCIL expenses exclude finance cost and
  D&A 47,100.67 + 864.03 + 3,669.29 = 51,633.99).
- Screener matches 41 values (whole crore); 11 differ by Screener's own definitions (recorded per entry).
- Maruti borrowings 0 (XBRL files 0).

## Ledger dedupe (production, 2026-12-05)
6,033,181 -> 2,681,019 rows (3,352,162 identical copies), 294 s; 3,000 sampled reads identical before/after.

## Tests
Full backend suite (after Phase 6): 1,498 passed (Phase 6 added `test_validation_advisor.py` 12, `test_assistant_guards.py` 15); 1 pre-existing unrelated failure (TradingView bond test, deselected).

## Claude spend to date: about $2.73 (≈ $0.29 through batch 3 + ≈ $0.10 batch 4 + $0.22 1f + $1.70 1g Opus gate + $0.16 1g Haiku gate + $0.26 Phase 6 pilot)
