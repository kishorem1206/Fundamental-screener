# Editorial report: audit and enhancement plan (ADANIPORTS reference)

Date: 15 Nov 2026. Inputs: `Pdf comparison.md` (the targeted brief at the top is the one followed), the Mindful Finance ADANIPORTS report (31 pp, 14 Nov) and our Editorial report FA-2026-000115 (28 pp, 15 Nov).

Principles (from the brief and the user):

1. **NSE first.** Every value NSE publishes comes from NSE: its MCP servers where they cover the value, otherwise NSE's own files and website feeds. Other sources stay only for values NSE does not publish. Where another module shows the same value from a different source, it is switched too.
2. **Fix before adding.** Correctness bugs in the current report are fixed first.
3. **No redesign.** Same report, same look, same scores and weights. Reuse existing engines; no duplicate calculations.
4. **Provenance.** Every value is tagged REPORTED, CALCULATED, BENCHMARK, THIRD-PARTY, PLATFORM AI or UNAVAILABLE. Missing is never zero.

---

## Part A — NSE as the source of truth

### What NSE's MCP servers provide (36 tools, checked live)

| Server | Tools | Gives |
|---|---|---|
| `bhavcopy/cm` (21) | get_stock_history, get_bulk_quote, get_ltp_by_date, get_52_week_high_low, moving_average, get_volume_analysis, get_corporate_actions, get_stock_vs_index, compare_stocks, get_index_history, get_index_snapshot, get_index_performance, get_index_valuation, compare_indices, get_index_movers, get_market_breadth, get_market_mood, get_top_movers, get_top_by_volume, search_symbols, nse_lookup_symbol | 5 years of official daily OHLCV for every security; corporate actions with adjustment factors; 52-week range; stock vs index return, beta and correlation; every index's history including its P/E, P/B and dividend yield; breadth; India VIX mood |
| `cmmkt` (15) | cm_get_stock_quote, cm_get_equity_stocks, cm_get_sme_stocks, cm_get_bond_stocks, cm_get_call_auction_stocks, cm_get_index_quote, cm_get_live_indices, cm_get_live_market_data, nse_get_gainers, nse_get_losers, nse_get_market_movers, cm_get_live_gainers, cm_get_live_losers, cm_get_data_status, cm_get_allstocks_status | Live quotes refreshed every minute, live index values, gainers and losers |

**What NSE's MCP does not give:**
- financial statements;
- shareholding;
- issued share count;
- company P/E;
- filings;
- intraday bars;
- global markets (Brent, US yields, gold, dollar index).

Of these, three come from other NSE routes: share count (NSE's equity-meta `issuedSize`, already read by the deep report), shareholding and filings (NSE's own feeds and XBRL). Company financials stay on NSE results XBRL plus Screener; Screener remains the house source for ROCE, as before.

**Quirks:**
- Bursts of calls get throttled. `get_corporate_actions` and `get_stock_vs_index` failed during this check.
- The live server has no data cached at weekends.
- Bulk daily data is therefore read from NSE's daily files, and the MCP is used per stock for backfill and checks.

### Values to switch

| Value | Today | Switch to | Where it shows |
|---|---|---|---|
| Daily stock prices, 3 years | **Yahoo** (1.64 million rows; NSE only checks the close) | NSE: the daily bhavcopy file for new days (Daily Market Intelligence already stores it, from Oct 2025, 3,757 symbols); MCP `get_stock_history` to backfill 3 years; split and bonus adjustment from NSE's corporate-action factors (`nse_mcp/history.adjust` already does this) | Every technical page: stages, trendlines, CANSLIM, market structure, combined score, RSI/MACD, live prices, portfolio |
| Price and day change in the report | Yahoo | NSE close and previous close | Report cover and key figures |
| 52-week range | Yahoo | NSE (MCP `get_52_week_high_low`; matches the report's ₹1,292–1,979, while Mindful's ₹1,298–1,943 is wrong) | Report, one-stock view |
| Market cap | `stocks.market_cap`, last updated 23 Aug 2026 (₹3.95 lakh Cr) while the run's own figure was ₹4.39 lakh Cr | NSE close × NSE issued shares, computed on the analysis date | Report, peers, screeners |
| Stock P/E | Yahoo trailing P/E | NSE close ÷ trailing four-quarter EPS from the filings (EPS stays REPORTED; the ratio is CALCULATED) | Report, valuation score input (weights unchanged) |
| Beta, return vs Nifty | Yahoo (Mindful says 1.21; the deep report has its own) | MCP `get_stock_vs_index`; fallback computed from NSE bars against NSE index bars | Report, deep report's cost of equity |
| Index values, index P/E/P/B/yield | Already NSE files | Keep; MCP only to fill gaps | Market pages, macro |
| Breadth, VIX | Mixed | NSE (bhavcopy breadth, MCP `get_market_mood`) | Market Structure, Market & Macro |
| Peer price performance | Yahoo (`fundamental/interpretation/peer_price_performance.py`) | NSE bars (MCP `compare_stocks` to check) | Report peers |
| Live intraday price | NSE website, with Yahoo as fallback | Add MCP `cm_get_stock_quote` and `cm_get_live_indices` as the second source; Yahoo becomes last resort | Live prices |
| Intraday 5-minute bars (portfolio day chart) | Yahoo | No NSE source: **keep Yahoo**, labelled THIRD-PARTY | Portfolio |
| Global macro (Brent, US 10Y, gold, DXY) | Yahoo/FRED | No NSE source: keep | Market & Macro |

**Effects of switching the price store:**
- Returns become price-only, adjusted for splits and bonuses but not dividends. That's NSE's convention and Mindful's too; Yahoo's figures currently include dividends.
- Every technical engine is rerun once on the new bars.
- Small differences in RS, stages and trendlines are expected, so a one-time before-and-after comparison is part of this work.

---

## Part B — correctness fixes in the current report

| # | Problem (page) | Root cause found | Fix |
|---|---|---|---|
| B1 | Bear case, risks, catalysts and monitoring points are printed inside the Bull case box with their raw field names; the Bear case box says "Not disclosed" (p.22) | The model returned malformed JSON: those fields were nested inside the `bull_case` list. Nothing checks the structure | Validate `ai_analysis` against its schema; repair this specific shape when it's unambiguous, otherwise retry once, otherwise leave the boxes empty with a note. Never render raw keys |
| B2 | "Net debt ₹65,998 Cr", net debt/EBITDA 2.89x (p.13, p.26) | The balance-sheet engine has no cash figure for the Sep-26 half-year, so it falls back to borrowings only (`leverage.py`, `BORROWINGS_ONLY_NO_CASH_FOR_PERIOD`) but still labels it net debt | Use the latest reported cash with its date, or label the figure "Borrowings (no cash figure for this period)". The ratio is shown only when it is a real net figure |
| B3 | Market cap ₹3.95 lakh Cr | Read from `stocks.market_cap`, which is three months stale | Part A |
| B4 | ROCE "Not disclosed" in the balance sheet section, while 14.0% is shown elsewhere (p.13) | That card reads the balance-sheet engine's own ROCE, which is empty | Show the one house ROCE (Screener), per the existing rule |
| B5 | FY26 EBITDA ₹24,117 Cr in the P&L bridge (p.2) vs ₹22,868 Cr in the income cascade (p.10); EBITDA margin 62.3% vs 59.0% | Two definitions: Yahoo EBITDA vs Screener operating profit | One EBITDA definition throughout (Screener operating profit, as in the cascade), named on the page; the other removed |
| B6 | "Deep research" pages: inverted standalone-vs-consolidated, wrong direction on payable days and the cash conversion cycle, stale promoter holding raised as a HIGH risk, "$39 billion", "significant leverage" at 0.65x, "profit conversion below 1%", "17% divergence" for 60.0 vs 60.1 (pp.23–27) | Written by the local llama3.2 3B model. The guard only checks that each number exists in the data, not that the statement about it is true; it picked 2022–23 promoter rows although the data holds Sep-26 (66.03%) | (a) Directions, trends and comparisons (rising/falling, larger/smaller, ownership change, standalone share) computed in Python and given to the model as finished statements; (b) a checker that rejects any sentence whose direction contradicts the computed one; (c) sections that only restate deterministic cards (balance sheet structure, working capital, cash-flow reconciliation, coverage) dropped from this part, since the cards already show them |
| B7 | AI summary says margins are declining, while the report's own margin trend says Stable (p.2, p.21) | The AI context carries the YoY change, not the trend classification | Give the model the computed trend label; the same direction checker applies |
| B8 | Margins printed with a ₹ sign (p.25); "5 fiscal years on record" above a 12-year chart (p.7); EBITDA-margin percentile 75th (p.3) vs 25th (p.25); "Recent news" from 2017 and 2022 (p.21) | Formatting and two different peer sets; the news list isn't date-filtered | Unit-aware formatting; the year count from the series actually charted; one peer set per report; news limited to the last 12 months, otherwise "No recent news in sources" |
| B9 | Data quality 94.4% next to "30% of 30 metrics" and "84% of 25" | Different denominators | One line under the score explaining each figure (the brief's request) |

A report check runs after every build: it recomputes figures that appear more than once and fails loudly if they disagree. That covers market cap, price, EBITDA, net debt, ROCE, scores and peer percentiles, and is the equivalent of Mindful's 37 checks.

---

## Part C — enhancements (the brief's list, mapped to what already exists)

The deep report (`app/fundamental/bie`, separate by the user's rule of 4 Oct) already computes much of what Mindful shows. The Editorial report gets **compact summaries** with a link to the deep report, not a copy of it.

| Brief item | Existing engine | What is added to the Editorial report |
|---|---|---|
| F. Independent valuation | `fundamental/bie/valuation.py`: DCF (FCFF), sum of the parts, peer P/E, sensitivity grid, 40/45/15 blend, assumptions stored as ANALYST_ASSUMPTION | One "Valuation lenses" card: price vs each method, upside or downside, key assumptions labelled as assumptions, and a range bar. Methods the deep report marks unreliable (e.g. DCF far below price for capex-heavy companies) are shown as such, not hidden. EPV is not built; it would be new and is optional |
| D. Acquisitions, goodwill, cyclicality | `fundamental/bie/acquisitions.py` (SEBI regulation-30 rows); goodwill in the filings | A compact card: deals with dates; goodwill as a share of equity and assets with its trend; cyclicality from 10–12 years of the stored series (years revenue fell, margin range, current position in that range). Python only |
| E. Management and ownership | `shareholding` (NSE) and `shareholding_screener` (to Sep-26); BIE governance and entities | Promoter/FII/DII by quarter with one-year changes; pledge; key management from NSE corporate governance filings if already in the archive, otherwise shown as unavailable |
| C. Segments | `bie` results extract (segment revenue, result, assets) | A segment table: revenue share, growth, PBIT margin, PBIT/assets. Shown only when the company reports more than one segment |
| A. Macro and industry | Market & Macro page (`app/markets/macro`), NSE index valuation, Market Structure (sector RS rotation) | A short "Market context" card: the stock's sector index vs Nifty 50 (NSE), sector RS quadrant, Nifty 50 P/E percentile (NSE), and only the macro series relevant to the company's sector. Facts are kept separate from interpretation |
| G. Technical summary | One-stock view (`glance.py`): combined/technical/RS scores, stage, trendline status, RSI/MACD/Bollinger/volume, CANSLIM, risk/reward | One "Technical position" card from those stored outputs (NSE bars after Part A): stage with evidence, trend above/below the 50- and 200-day averages, RS vs Nifty 50 and sector, trendline status and level, and what would invalidate the setup. No new engine |
| H. Bull / bear / what to monitor | `ai_analysis` + `fundamental/bie/editorial.py` (rule-based risk register, monitoring triggers) | Fixed rendering (B1). Monitoring points include the deep report's rule-based triggers and the next results date; AI text tagged PLATFORM AI |
| B. Value chain | Nothing reliable stored | **Not proposed.** Mindful's version lists industry-level suppliers and customers, which isn't company-specific. Named relationships from the company's own filings could be added later from the deep report's entity read |

**Not in the app and not proposed now:** the twelve strategy screeners Mindful scores (Minervini VCP, Qullamaggie, Livermore, Zanger, Kell, Harris, Elliott Wave, Multibagger Lab, the momentum factors). The brief assumed they existed; none do. Building them is a separate project. Until then, the technical card reads the engines the app does have.

---

## Order of work

**Status (15 Nov 2026):** Phases 1–3 built, including the follow-ups below. Verification (step 4) run on ADANIPORTS, HDFCBANK, TCS and NESTLEIND.

Follow-ups built after the first pass:
- **P/E:** NSE's own published P/E (`pdSymbolPe`) is used instead of close ÷ trailing EPS. The user's NSE-first rule (a value NSE publishes comes from NSE) supersedes the Part A row.
- **Beta:** computed from NSE prices against Nifty 50 (one year of daily price-only returns, `research_context._beta`). Yahoo's beta is dropped from the stored market data; nothing else read it.
- **B5:** one EBITDA definition (Screener operating profit) in the bridge, the latest-margin card, the year table and the peer table. Peers get the same Screener override as the company. Net debt/EBITDA without a period cash figure is annual net debt ÷ Screener operating profit.
- **B7:** the AI is given the report's own margin trend labels (P&L engine), and any sentence contradicting them is removed and noted (`ai_schema.check_directions`).
- **B1:** shape check with one retry (`ai_schema.shape_problems` / `finalise`).
- **Report check:** `app/reporting/report_check.py` is a pipeline stage before the PDF. It covers price, market cap, P/E, EBITDA margin, ROCE, net debt/EBITDA, the PAT-margin peer percentile and the overall score. A mismatch fails the stage and shows a banner at the top of the report.
- **Market context:** the sector's macro series (a fixed map, `SECTOR_MACRO`) and FPI flows. **Monitor:** next results meeting, or the SEBI due date. **Key management:** shown as unavailable (no NSE governance data in the archive).
- The M1 label said EBITDA margin; the code ranks PAT margin, and the label is corrected.
- **Remaining Mindful gaps (A–H), built later on 15 Nov at the user's request:** in the report and in the analysis tabs (Sector, Overview, Risks & Catalysts, Scores).
  - Industry drivers, value chain (BRSR), segment growth and drivers, organic vs acquired growth with a goodwill cross-check, sensitivity to GDP.
  - Board and management changes from NSE filings, governance events.
  - EPV, historical P/E and P/B with margin of safety; a daily/weekly/monthly trend table with the app's screens.
  - Not built: new fetchers for port cargo (Indian Ports Association) and EXIM trade (Commerce Ministry). Their sites were unreachable or had moved, and a further check was blocked.

1. **Phase 1 — NSE source of truth (Part A).**
   - Backfill 3 years of NSE bars.
   - Switch the price store and the market cap, P/E, beta and 52-week sources.
   - Rerun the technical engines once, with a before/after comparison.
2. **Phase 2 — report correctness (Part B)** plus the post-build report check.
3. **Phase 3 — enhancements (Part C):** valuation lenses, acquisitions/goodwill/cyclicality, ownership, segments, market context, technical position, bull/bear/monitor.
4. **Verification, once at the end** (per the standing rule): ADANIPORTS plus a bank, an IT company and a single-segment company. The web report and the PDF are compared, and the full test suite is run.

## Decisions needed

1. **Price store:** switch stock bars from Yahoo to NSE (split/bonus-adjusted, not dividend-adjusted)? All technical pages are recomputed once.
2. **Deep report summaries:** the Editorial report shows short summaries from the deep report (valuation lenses, acquisitions, segments), with a link to it. This keeps the 4 Oct rule that the deep report stays a separate report. Agree?
3. **"Deep research" pages:** keep them with the fixes in B6, or remove them? The rest of the report already states the same data deterministically.
4. **Strategy screeners:** confirm they're out of scope for now.
