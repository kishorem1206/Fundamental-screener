# What the app already works out

What exists today, what can be reused, what disagrees with itself, and the faults found while reading. Read from the code and the live database (read only) on 24 December 2026. Paths are relative to `backend/app/` unless they start with `frontend/`.

## In short

- **Most of the thinking is already there.** Of the 167 rules planned, 119 only read a result the app calculates today, 13 can be worked out from stored data, and 35 need new logic, mostly for Open interest and lists.
- **Ten places already explain something.** The new feature joins them up. It does not start again.
- **No page-wide explanation layer exists.** Each place has its own prompt, check and cache, and the checks differ.
- **25 faults were found.** None was fixed in this audit. 17 of them would make a summary say something wrong, so each is fixed or avoided in its phase.

## 1. Places that already explain something

| Where | What it does | Uses a model | Reuse |
|---|---|---|---|
| AI range, `technical/chart/ai_range.py` | Numbered facts with sources, worded by a free model, then numbers compared | Yes | The pattern. Its check is too loose (fault 6) |
| Combined Score explanation, `fundamental/framework/explain.py` | Stores the text with a hash of its inputs, checks it, falls back to fixed text | Yes | The hash and fallback pattern. Its prompt states an action word, so not the prompt |
| Report editorial, `bie/editorial.py` | Discards the whole answer if any number is not in the evidence | Yes | The strict stance |
| Validation advisor, `fundamental/validation/advisor.py` | `grounded()` checks that quoted text is in the source | Off | The idea of grounding |
| AI Analysis tab | Long text on a company | Yes | Not reused. Its numbers are not checked against its input |
| Market analysis, `fno/analysis/daybrief.py` | Fixed sentences from stored closes | No | The model for fixed sentences |
| Stock drawer, `glance.py` | One stock's reading from every page | No | Input for shared stock facts |
| Report cards, `reporting/research_context.py` | Cards with a version number | No | Version pattern |
| Bollinger, `technical/bollinger/refine.py` | Rule-written summary for one stock | No | Reused as it is |
| Opportunities, `technical/opportunities/` | `why`, `pending`, `invalidation` per stock | No | Reused as it is |

`/api/technical/stocks/explain` calls no model, despite its name.

## 2. Rule modules to call, never copy

| Subject | Module | Gives |
|---|---|---|
| RSI, MACD | `technical/mtf/rsi.py`, `technical/mtf/macd.py` | State, reasons |
| Divergence | `technical/divergence/engine.py` | Type, pivots, strength |
| Bollinger | `technical/bollinger/classify.py`, `technical/bollinger/confluence.py` | Class, reasons, score parts |
| Stages | `technical/stages/classify.py` | Stage, conditions met and unmet |
| Trendlines | `technical/trendlines/` | Line, touches, status, reason |
| Elliott | `technical/elliott/` | Count, zone, failure price |
| Combined Score | `convergence/score.py`, `convergence/risk_reward.py` | Class, ten gates, parts, confidence |
| Margins and profit | `fundamental/calculations/pl_intelligence/` | Direction, flags |
| Balance sheet | `fundamental/calculations/balance_sheet_intelligence/red_flags.py` | Flags with evidence |
| Cash flow | `fundamental/calculations/cash_flow_intelligence/conversion.py`, `forensic_patterns.py` | Bands, patterns |
| Industry rules | `fundamental/sectors/` | Limits and flags for 34 sectors |
| Industry comparison | `fundamental/ratios/` | Business model, peers, reference bands |
| Market structure | `markets/structure/structure.py` | Quadrant, price state, condition |
| Open interest | `by_strike` in `fno/analysis/timecharts.py` | Change per strike for a window |
| Build-up words | `action` in `fno/analysis/screener.py` | Label with minimum sizes |
| Volatility | `fno/analysis/history.py` | IV against its past |
| Participants | `fno/analysis/flows.py` | View and strength |
| Portfolio | `portfolio/trade_engine.py`, `portfolio/analysis.py` | Results, limits, correlations |

**Settings pattern to copy:** `convergence/settings.py`. Each threshold has a default, a range and a description. Saved overrides are read at run time, and the version string changes with them.

**Rules that exist only in the browser** and must move to the server before a summary can use them:

| Rule | File |
|---|---|
| Views of the RSI, MACD, Bollinger and Elliott lists | `frontend/src/pages/technical/components/BollingerPage.tsx`, `MtfPage.tsx` |
| Words on the technical dials | `frontend/src/pages/technical/chart/screens/derive.ts` |
| Checks on a planned trade | `frontend/src/pages/technical/chart/panels/plan.ts` |
| Seven checks of the Daily research shortlist | Markets › Daily page |
| Futures OI word | `frontend/src/pages/fno/ChainInfo.tsx` |
| Volatility words | `frontend/src/pages/fno/side.tsx`, `Volatility.tsx` |
| Backtest verdict | Backtest page |
| Monthly cash totals | FII / DII page |

A rule is moved, not rewritten: the page then reads the server's result, so there is one copy.

## 3. The model connection today

| Item | Finding |
|---|---|
| Entry point | `ask_free()` in `llm/client.py` |
| Order of models | GPT-OSS 20B, then GPT-OSS 120B, then a local Llama 3.2 3B |
| Output | JSON mode with the schema written into the prompt. Groq's strict schema mode is not used |
| Effort setting | Not sent |
| Pacing between calls | Only inside the parallel analysis runner (`orchestration/lanes.py`). A new endpoint must take its own place in the queue |
| Usage record | Totals per run in `fa_agent_runs`. Nothing per request |
| General cache of explanations | None |
| Permission for AI features | A list of addresses in `auth/policy.py`. It covers POST, PUT and DELETE only, so the new endpoint must be a POST and be added to that list |

**What this means:** the button must not use the normal order of models. It uses 20B or fixed sentences.

## 4. Where the app disagrees with itself

A summary must name which one it uses. None of these is a fault by itself, since most come from different purposes.

| Subject | Versions today | Summary uses |
|---|---|---|
| Debt to equity limit | 0.75 and 3.0 (balance-sheet flag) · 0.3 and 1.0 (archetype) · 2.0 (Risks tab) · 2, NBFC 10, bank 20 (score) · 1 and 2 (deep report) · 0.5 to 2, NBFC 10 (industry rules) | Industry rule first |
| Cash conversion | Cash flow ÷ profit before working-capital changes · 3-year cash flow ÷ profit · free cash flow ÷ profit, with three limits · deep report's 0.7 | The full name of the ratio, always |
| Margin "trend" | Latest year against the one before · four-year direction · last four quarters against the four before | Four-year direction, window named |
| "IV percentile" | Five calculations under one name | `standing` in `fno/analysis/history.py`: like with like |
| Build-up words | Three calculations; two have no minimum size | `action` in `fno/analysis/screener.py`: price 1%, OI 3% |
| FII and DII view | Three tags for one day | The Summary tab's |
| Valuation words | Header (`calculations/scoring.py`) and framework (`framework/valuation.py`) | The page's own, named |
| P/E on Indian Hotels | GOOD by hotel levels, "Very High Valuation" by one level for all | Both, with the reason. Built on 24 December 2026 |
| "Combined" number | Framework and convergence | Convergence |
| Relative strength | Against the Nifty 50, Nifty 500 or a sector index | The benchmark is named |
| "3M" | Calendar months or 63 sessions | The dates |
| Portfolio value | Broker holdings · live overlay · trade ledger · last import | Named on every finding |
| "Best holding period" | Three definitions | Total profit, named |
| Yearly volatility | √252 on both since 24 Dec 2026 (the stock screen used √365) | √252. The chart's Historical Volatility indicator keeps √365, as on TradingView |

## 5. What the app's own tests found

These limit how strongly anything can be worded.

| Reading | Result in the app's own test | Wording effect |
|---|---|---|
| Stage | "Weak predictor" | A place in a cycle |
| Trendline setups | Did not clearly beat an ordinary stock | No promise after a break |
| Combined Score class | Four weeks of data, "not evidence" | A way to sort research |
| Big-moves checks | No edge found | Said as such |
| Elliott zones | Measured against chance, cases overlap | The two percentages side by side |
| Largest OI strikes as limits | No edge (measured for this audit) | "Often watched", nothing more |

## 6. Faults found

Fixed ones say so; the others stand. **Blocks** means a summary would repeat the error, so the named phase fixes it or leaves the reading out.

| # | Fault | Where | Blocks |
|---|---|---|---|
| 1 | "Long-term trades dominate returns" appears at any share, even a small one **Fixed in A6: the heading now says which side made most of the profit.** | `portfolio/trade_engine.py:785` | A6 |
| 2 | A missing XIRR becomes 12% and is still called "Your XIRR" **Fixed in A6: the choice then reads "12% (no XIRR yet)".** | `frontend/src/pages/portfolio/pages/Projections.tsx:42` | A6 |
| 3 | The Overview loads a picture from an outside site that shows whether you beat the Nifty. The site can see the visit | `frontend/src/pages/portfolio/pages/Overview.tsx:90` | |
| 4 | The assistant sends earlier answers, including portfolio text, again with later questions | `routes/technical/chat.py:121` | |
| 5 | The stored total of futures OI leaves out the contract that ends that day, so monthly expiry looks like unwinding **The Explain rules avoid it since A1; the screener still has it.** | `future_oi`, used in `fno/analysis/history.py:174` | A1 |
| 6 | AI range ignores plus and minus signs, shows text that failed its check, and needs no AI permission | `technical/chart/ai_range.py` | |
| 7 | Balance-sheet flags for working-capital drag and liquidity never receive their inputs. Three others always lack a source. One archetype cannot be reached | `fundamental/calculations/balance_sheet_intelligence/red_flags.py:217` | A4: listed as "not tested" |
| 8 | Gross margin shows the arrow of another margin. Net debt to EBITDA and interest cover show the arrow of debt | `frontend/src/pages/full-analysis/tabs/FinancialsSection.tsx:117` | A4: arrows not used |
| 9 | "vs sector avg" is printed for a median of peers | `frontend/src/pages/full-analysis/tabs/SectorSection.tsx:116` | |
| 10 | Zero is treated as missing in four list rules | `technical/opportunities/categories.py:357`, `technical/opportunities/screens_more.py:127`, `technical/opportunities/screens.py:115` and `technical/opportunities/screens.py:250` | A3 |
| 11 | "Approaching 60 again" can be given while RSI falls. Hidden bearish divergence has a label but no detector | `technical/mtf/rsi.py` | A2 |
| 12 | The Bollinger summary can print "Confirmed … (developing)" | `technical/bollinger/refine.py:99` | A2 |
| 13 | Yearly volatility used √365 | `technical/chart/screens.py:197` | Fixed 24 Dec 2026: √252, the user's choice |
| 14 | Daily sector classes use the Nifty 50 while the page says Nifty 500 **Fixed in A7a.** | `markets/structure/brief.py:13` | A7 |
| 15 | A leading index in a downtrend gets the text "Close to the benchmark, with no clear relative trend" **Fixed in A7a** (stored texts follow at the next recalculation). | `markets/structure/structure.py:90` | A7 |
| 16 | Average market cap in the industry table counts a missing one as zero | Explore page | |
| 17 | Missing data scores 50, and valuation without a P/E reads FAIR | `fundamental/calculations/scoring.py:823` | A5: said as "no data" |
| 18 | The verdict on Big moves is typed into the page, not read from the test **Fixed in A7b: the server reads it from the test.** | `frontend/src/pages/fno/StudyView.tsx:125` | A7 |
| 19 | Two Trendline tiles only set the status filter, not what their names say | Trendline Pressure page | |
| 20 | The 10% limit on Review is checked per account row, so one stock in two accounts can pass **Fixed in A6: all accounts are added together.** | `portfolio/analysis.py` | A6 |
| 21 | The Technical Screener still says "five setups"; there are 32 lists | `frontend/src/pages/technical/TechnicalScreener.tsx:27` | |
| 22 | "Far above 1.3 or below 0.7 is unusual" for PCR has no calculation. For NIFTY 0.7 is about the lower quarter **Fixed in A1: the help text gives measured ranges.** | `frontend/src/pages/fno/OpenInterest.tsx:31` | A1 |
| 23 | With too little history, "3Y" and "5Y" growth quietly use fewer years | `fundamental/calculations/engine.py:96` | A4: real span stated |
| 24 | One day of FII data can carry three different tags on three tabs **Fixed in A7b: one tag, the Summary tab's rule.** | FII / DII page | A7 |
| 25 | `backend/.env.bak-20261207-094531-before-groq` was not ignored by git and might hold keys. It was not opened | `backend/` | Deleted 24 Dec 2026 at the user's word |
| 26 | The Risk/Reward text printed the least distance (5%) as the real distance of a nearer level. Tata Steel: 1.7% shown as 5% **Fixed in A5: "-1.7% to the 20-week low, counted as -5%". Scores are unchanged; stored texts change at the next recalculation.** | `convergence/score.py` | A5 |
| 27 | The Daily Log failed for a person without any trades **Fixed in A6.** | `portfolio/trade_analytics.py` | A6 |
| 28 | Scores and Editorial Report went blank when an older analysis lists a promoter flag without its points **Fixed in A8.** | `frontend/src/pages/full-analysis/tabs/ScoresSection.tsx`, `EditorialReport.tsx` | |
| 29 | Five older analyses hold a three-year growth rate that their own yearly figures do not give (Vadilal Enterprises 16.8%, its years 9.4%). The page still shows it; running the analysis again replaces it | stored analyses | A8: the summary uses the years |

Two scoring questions left open by the validation audit were settled on 24 December 2026, outside this study: the two P/E readings now explain each other, and a small promoter pledge costs points in proportion. See [FIX_STATUS.md](../audits/full-analysis-validation/FIX_STATUS.md).
