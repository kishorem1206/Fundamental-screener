# Findings (2026-12-05)

Each entry: what was found, the evidence, what was done.

## Production problems found and fixed
1. **BSE company lookup returns 403 on every request** (PeerSmartSearch). Earnings-call and bank-filing
   ingestion never received a document; HDFC Bank's AI analysis had no bank metrics at all.
   Fixed by switching to NSE (user's request, NSE-first rule). The NSE MCP servers have no filings tools
   (market data only), so NSE's website feeds are used:
   - Bank results: NSE integrated-filing **XBRL** (exact P&L lines, GNPA %, NNPA %, ROA, source `NSE_XBRL`,
     HIGH) + the results PDF from the "Outcome of Board Meeting" announcement for capital adequacy, advances
     and deposits (`NSE_FILING_OCR`, MEDIUM). Code: `ingestion/banking_ingestion.py`.
   - Transcripts: `nse_concall_client.find_transcript_filings`, broadened because Infosys files transcripts
     under "Updates". Source `NSE_CONCALL`.
2. **NSE's nsearchives host truncates some PDFs** at exactly 983,040 bytes (with a matching Content-Length).
   `nse_client.download_pdf` checks for `%%EOF` and fetches the same path from archives.nseindia.com. The
   feed also links `nsearchives.nseindia.in`.
3. **Tesseract OCR scrambles results-table columns**: HDFC Bank's CAR row came out "19.57% 19.95% 18.87% ..."
   (current quarter third), so the model took last quarter's 19.57%. The bank path now reads the PDF's own
   text layer (`_results_text`), OCR only as fallback.
4. **Yahoo insider-activity ingest crashed** whenever Yahoo listed a transaction twice (autoflush off: the
   existence check can't see rows added in the same batch), and `ingest_all` reused the failed session, so
   dividends, splits, consensus and estimates were lost too. Also `insider_name = NULL` never matched. Fixed:
   in-batch dedupe, IS NULL matching, each step in its own savepoint (`db.begin_nested()`), news deduped by url.
   INFY now stores 45 insider rows; a rerun adds 0.
5. **Metric ledger appended identical copies on every run**: 6,033,181 rows for ~2.68 M distinct values.
   `insert_metric_value` now refreshes an identical row (retrieved_at + provenance) instead of copying it, so
   reads resolve exactly as before. Production cleaned 2026-12-05 (user approved): -> 2,681,019 rows, backup
   table `fa_metric_data_points_removed_20261205`, 3,000 sampled reads unchanged.
6. **Annual-report amounts stored as crore regardless of the report's unit**: Maruti (INR million) would be
   10x too large, PTCIL (lakhs) 100x too small; the raw-material-to-revenue ratios with them. Amounts are now
   converted using the unit nearest the number on its page (inline > nearest statement > report majority).
7. **Local Llama copies the prompt's example brand** ("Ujala") into other companies: production has it for
   ENGINERSIN and GPTHEALTH (not deleted; user to decide).
8. **Model calls could hang indefinitely**: the SDK timeout bounds each socket read, not the request; one Haiku
   call stayed open 20 minutes. All Claude and Groq calls in `ask()` now run under a hard deadline
   (`_within`, daemon thread); past it the call counts as a timeout and the failure policy applies.
9. **NSE integrated results feed sends `.../corporate/null` as the PDF link**: treated as missing
   (`NseFilings._real_url`).

- **2026-12-06, nightly company-KPI reads drained the API balance.** The first 20:30 daily run after `LLM_PRIMARY=claude`
  sent each due filing to Opus (2 passes, $0.25-1.20 a filing; app log $17.43 for 70 calls, 20:42-21:38). Under Gemini the
  free daily allowance had capped the step at about 90-100 filings a night (`QuotaUsed`); in Claude mode only the 60-minute
  limit applied, against a backlog of 1,780 filings from the results season. It stopped when the balance ran out (400s; 67
  filings marked FAILED, retried by Gemini on later nights). Fix (user): `config.company_kpi_reader` = "gemini" by default,
  `extract.uses_claude()` requires both switches; test `test_gemini_reads_in_claude_mode_unless_the_kpi_reader_is_claude`.
  Lesson: before switching a nightly step to a billed model, size its backlog and give it a spend cap.
  Then (user): no scheduled or background job uses Claude at all; `app/jobs/free_models.py` forces the free models for
  every step the launchd scripts, the chain runner and the backend's catch-up start.

## Model behaviour observed (GPT-OSS / local Llama vs Haiku / Opus)
- GPT-OSS put ICICI's NPA **amounts** (23,846.59) in the NPA **%** fields; the ledger's plausibility guard
  rejects them, so the ratio goes missing. Haiku: 1.38 % / 0.35 %, correct.
- GPT-OSS reported Pine Labs' full-year contribution-margin **guidance** (73 %) as the quarter's figure.
- GPT-OSS invented an HDFC slippage ratio of 1.07 % (not in the report).
- GPT-OSS took HDFC's full-year interest earned (307,522) for the quarter.
- GPT-OSS asserted unsourced facts in the AI analysis ("robust deposit base") when bank metrics were empty;
  Opus said the metrics were missing and lowered conviction.
- Groq rate limits: most extraction calls fell back to local Llama (24 of 32 in the batch-2 pilot, 7 of 8
  guidance batches); the annual-report guard discards those answers, guidance stores them.
- Haiku with a schema: refuses to guess when a note shows two candidate lines (accrued expenses current vs
  non-current) until the prompt says which; mislabels scrambled two-column MD&A text (geography), fixed by
  reading the audited notes.
- One stray screen condition (`indicator: null`) from Haiku: filtered in `chat_agent`.

## Design decisions (and why)
- Phase 6 assistant figure check: tool results are stored for the check with `ensure_ascii=False`. With the default,
  "₹3,980.10" became "\u20b93,980.10" and the digits of the escape fused with the price ("93,980.10"), so a correct
  live quote looked unchecked (found by a test).
- Phase 6 advisor refetch: only planned and recorded. Running a step again mid-analysis is an action, and in
  `record` mode nothing acts on validation; executing it belongs with `enforce` (separate approval).
- `llm_primary` is the rollback switch; every migrated site keeps today's exact call in "groq" mode
  (verified by bench replay: byte-identical request bodies).
- Schemas are sent in `output_config.format` and validated after `stop_reason` is checked; the SDK's parse
  helpers validate as soon as a text block ends and would raise on a truncated reply first.
- A mid-stream error is an `APIStatusError` with HTTP 200; errors are classified by the API error type.
- Opus uses server-side `fallbacks: "default"` (beta `server-side-fallback-2026-07-01`); Haiku has none.
- Groq fallback answers are flagged (`used_fallback`) and existing guards keep discarding them
  (`extract_json` sets `llm_client.last_used_fallback` per thread).
- Number check (`fundamental/validation/grounding.py`): a stored number must be printed in the text the model was sent;
  scale changes only where the prompt asks for them (EXACT, PERCENT, CONVERSIONS).
- Annual-report locator: note areas (ppe, other_liabilities, raw_material, energy_cost, revenue_geography)
  read statement pages first, front matter as fallback; "other financial liabilities" gets its own peak;
  basis per value = statement section that prints the amount, else the sentence near it, else the area label.
- Assistant loop (1f): `client.ask_turn()` is one tool-loop step with the shared failure policy but no Groq
  step. If Claude gives no answer before any tool has run, the whole message goes to today's Groq loop; once
  a tool has run, it ends with "That is done, but I could not finish my answer" instead, because a fresh
  Groq loop could repeat actions (start another analysis, open pages twice). Tools are strict
  (`additionalProperties: false`), built from the one Groq-form list; tool_choice stays auto (Opus 5.5 rejects
  forced calls); not streamed (8,000 max tokens), so tool inputs arrive whole; one 180 s deadline per reply.
- Claude reads up to 40,000 characters per annual-report area (Groq stays at 8,000 for its TPM cap).
- Gold sets: the filing figure is the gold value; Screener's figure is kept alongside with the reason when it
  differs (Screener puts exceptional items in other income, leases in borrowings, nets totals, puts FX in
  investing cash flow).

- Labels (1h): the AI-analysis card always said "GPT-OSS 20B via Groq" (the stored analysis carried no model
  name); in Claude mode `ai_analysis.model` is now the model that answered. The decision explanation's label
  (CombinedScore.tsx, framework.html.jinja) only knew author "gpt-oss", so an Opus explanation would have been
  labelled "from the rules"; it now names any model and keeps "rules" for the rule text.

## Bench and replay
- The OpenAI and Anthropic SDKs use **httpx2**, not httpx: the cassette patches requests, httpx, httpx2,
  curl_cffi (yfinance) and the Playwright fetchers; replay blocks non-local sockets.
- yfinance's crumb is process-wide state: subset replays need the other stocks' cassettes (`shared_dirs`).
- Bench analysis ids continue the production sequence; bench reports go to `reports/bench/` (a bench HTML in
  `reports/` would have been served for production's same-numbered analysis).
- macOS stops the monotonic clock in sleep: timing runs need `caffeinate -i`.
- Postgres container's /dev/shm is 64 MB: VACUUM with `max_parallel_maintenance_workers = 0`.
- Plain replay answers instantly, so it can't show speed. Phase 7 replays each answer after its recorded request
  time (`Cassette(latency=latency_from_traces(...))`, the wait is outside the lock so parallel requests overlap).
  A groq-mode benchmark therefore makes no live call at all: Groq's rate limit does not apply.
- The bench seed predates migration 0076: the benchmark brings `screener_bench` to head after each reset
  (it asserts the database name first).

## Found in Phase 7 (pre-existing, not changed)
- **Valuation uses a market-cap list cached for the day.** `fundamental/framework/valuation.py::_universe(end)` is
  `lru_cache`d per process by date. A full analysis stores a fresh Screener market cap, but if the list was
  built earlier that day the valuation keeps the older cap scaled by price (PTCIL: 43,859.4 from the 19 Nov
  cap vs 43,796.0 fresh, 0.14%). Seen as a difference between a five-stock replay and a single-stock replay; in
  the running backend it lasts until the date changes or a restart. Scores were unchanged in the case seen.

## TANLA report review (2026-12-06, FA-2026-000140, fixed)
Checked against NSE XBRL (bie_facts) and Screener; each fix applies to every company.
- **Goodwill "rose ₹265 Cr"**: `research_more.growth_mix` summed every bie_facts row for the date; TANLA's FY26
  goodwill (264.55) was on file from two filings. Now one row per date and dimension (latest): change 0.
- **Payable days 88.30 beside a cycle of 82**: Screener's cycle leaves payables out when it has no payable days
  (82 = debtor days); the 88.30 was Yahoo's "payables" (≈ ₹1,069 Cr implied) ÷ revenue. Filed trade payables are
  ₹678.76 Cr → 56.1 days. Payable days now Screener → NSE XBRL trade payables → Yahoo; a year whose Screener cycle
  excludes payables nets the filed days (TANLA FY26: 82 − 56.1 = 25.9) or, with only Yahoo's figure, shows none.
- **Net debt −₹673 Cr**: the Sep 2026 half-year column (borrowings ₹75 Cr) took Yahoo's "FY2026" cash, i.e. March's
  ₹748 Cr (Sep cash per XBRL: ₹719 Cr). Cash is now paired only at a fiscal year end
  (`snapshot.is_fiscal_year_end`); otherwise the annual net debt is shown with its year (FY26: −₹695 Cr = Yahoo debt
  ₹52.7 Cr, likely leases, − cash ₹748 Cr). The current-liabilities pairing has the same date mismatch (own-method
  ROCE only; the ROCE shown is Screener's): not changed.
- **Two net cash figures**: −₹695/−₹673 Cr = borrowings − cash and equivalents; ₹1,089 Cr (EPV) = cash 748.01 + other
  bank balances 315.62 + current investments 25.48 − borrowings 0 (XBRL). Both are now labelled with their definition.
- **"Net Debt/Equity 0.03×"**: the IT framework's label on gross `debt_to_equity`; now "Debt/Equity (gross)".
- **Revenue per employee "42,355.80 USD k"**: the IT fallback divided Yahoo's rupee revenue by headcount (₹ thousand,
  not US$) and scored it at the top band. Removed: only the ledger's US-dollar figure is used (no FY rupee/dollar rate
  is stored; `macro_points.usd_inr` starts 2026-10-30). Changes the IT score of companies that relied on it.
- **"Deleveraging" catalyst** with net cash: needs net debt > 0 now; the AI context says `debt_trend: NET_CASH`.
- **"IT services company"**: the AI context now carries NSE's basic industry (TANLA: Software Products) and the
  prompt says the framework name is only the scoring template.
- **"High conviction" beside "cautiously attractive"**: `ai_schema.check_conviction` lowers HIGH to MEDIUM when the
  summary hedges, recorded in `_checks`.
- **Peer P/E**: the reviewer's "63.9× (Capillary)" was wrong: Capillary (76.8×) is above the 60× limit; the median is
  Subex's 40.0× of Subex 40.0, Nucleus 13.6, Ramco 54.0 (Quick Heal loss, Technvision no statements). The card now lists
  peers used and left out. Route Mobile is not a peer because NSE classes it Telecom (Other Telecom Services):
  user's decision whether to add an override.
- Tests had followed backend/.env's `LLM_PRIMARY`; `tests/conftest.py` pins groq.

## Phase 8 (nightly chain)
- Before Phase 8 the 20:30 `daily.sh`, the backend's live catch-up (after NSE's evening file, every 15 min) and its
  recalculation each guarded only against themselves inside one process (thread locks), and catch-up and
  recalculation did not exclude each other: the same steps (prices, price scores, CANSLIM, stages, ...) could run
  twice at once. Chain mode puts all of them behind one `fcntl` lock; the scripts' default path is unchanged.
- `prices.runner` fetches NSE's daily file itself (`bhavcopy.update`), so `daily.runner` running later in the
  chain is not an ordering fault.
- Declared independent (may run beside the price chain with >1 worker): broker imports, macro/FPI/news, company
  KPIs. The price chain keeps the script's order step by step: which earlier step each reads has not been
  audited, so no parallelism is claimed there. They hit NSE from separate processes, so Phase 5's lanes don't
  pace them; a ramp step needs approval.
