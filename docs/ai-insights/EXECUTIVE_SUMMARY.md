# AI page summaries: summary and decisions

**What this is:** the plan for a button on each page that explains what the page shows now. The app makes every finding with fixed rules. GPT-OSS 20B on Groq was meant to put them into words, but a trial showed no gain, so that part is off. **Built (24 December 2026):** the button, the panel and fixed sentences on every page that has something to explain.

## The conclusion

**It can be done, and most of the thinking already exists.** The app would need 167 rules. It already works out 119 of them, 13 can be calculated from stored data, and 35 are new, mostly for Open interest and for lists.

**The app's own fixed sentences can carry the whole feature.** The AI trial confirmed it: in 10 calls the model either copied those sentences, lost figures or changed the meaning ([A0B_TRIAL.md](A0B_TRIAL.md)).

**All phases, A0a to A8, are done.** What the last checks found is in [PHASED_IMPLEMENTATION_ROADMAP.md](PHASED_IMPLEMENTATION_ROADMAP.md#a8-checks-across-pages-speed-and-cost).

## Your decisions

| # | Decision | Recommended | Needed before |
|---|---|---|---|
| 1 | Start A0a | **Approved and built 24 December 2026** | A0a |
| 2 | Icon | **Decided 24 December 2026:** speech bubble with "Explain" | A0a |
| 3 | AI trial | **Done 24 December 2026** with 10 calls. Recommended: keep the AI off | A2 |
| 4 | Daily cap | 40 calls, 100,000 tokens. Matters only if the AI is switched on | |
| 5 | Portfolio, positions and orders | **Decided 24 December 2026:** fixed sentences only, no Groq calls | A6 |
| 6 | Yearly volatility on the stock screen: √252 or √365 | √252, as on the F&O pages. Chosen and done 24 Dec 2026 | A2 |
| 7 | Business models for the largest industries | Approve on the Assumptions page | A4, for position in the industry |

Thresholds marked [choice] in the catalogue are listed for you at the start of the phase that uses them. There are few, and none is hidden.

## Your 12 questions

**1. What can be interpreted on every page?**
129 pages, tabs and panels were found. Nearly all can answer three things: what state is this in, how unusual is it, and what disagrees. Open interest can say where contracts changed and how large that is. Fundamentals can say how the business, balance sheet and valuation compare with its own past and industry. About a dozen have nothing to interpret, such as settings, notes and plain lists. Details: [PAGE_INTERPRETATION_FRAMEWORK.md](PAGE_INTERPRETATION_FRAMEWORK.md).

**2. Which can be fully deterministic?**
All of them. Every one of the 167 rules ends in a fixed class and a fixed sentence. The AI is optional.

**3. Which rules exist already?**
119, in the RSI, MACD, Bollinger, Elliott, stage, trendline, score, fundamentals, market, F&O and portfolio modules. They are called, not copied. Details: [EXISTING_ANALYSIS_AND_RULE_AUDIT.md](EXISTING_ANALYSIS_AND_RULE_AUDIT.md).

**4. Which must be added?**
35 new ones: most of Open interest, what a filtered list holds, how old the data is, which findings disagree, and a guard for scores of 50 that mean "no data". Another 13 only need a calculation on stored data.

**5. What data is missing?**
Mainly 60 days of OI by the minute (about the end of March 2027), approved business models, and items from annual report notes. Some things no data here can show: who opened a position, why a price moved, or where it goes next. Details: [DATA_DEPENDENCY_AND_GAP_ANALYSIS.md](DATA_DEPENDENCY_AND_GAP_ANALYSIS.md).

**6. What exactly does the AI receive?**
At most 8 findings: an id, a class and the app's own sentence with blanks instead of figures, plus the pairs it may join. No prices, no stock name, no tables. It returns sentences with the same blanks, and the app fills them. Details: [LLM_INPUT_OUTPUT_CONTRACT.md](LLM_INPUT_OUTPUT_CONTRACT.md).

**7. What must it never decide?**
Figures, classes, thresholds, causes, forecasts, support or resistance, and anything about buying or selling. Thirteen checks run on each answer. One retry, then the app's own sentences.

**8. How are calls and tokens kept low?**
Only a click can cause a call, and only for a set of findings not worded before. Expected: about 12 calls and 23,000 tokens a day at first, half that later (estimates). Groq's pages give between 100 and 1,000 requests a day for this model. The design assumes 100.

**9. How do saving and renewal work?**
Wording is saved by its findings, figures by the exact page state. A price move refills the figures at no cost. New wording is made only when the set of findings, a rule, the instruction or the model changes. Details: [LLM_COST_AND_CACHING_DESIGN.md](LLM_COST_AND_CACHING_DESIGN.md).

**10. Where does the icon appear?**
At the right end of the page title, beside the "i", on every page with something to explain. On lists, also in an opened row. Details: [AI_SUMMARY_UI_UX_BLUEPRINT.md](AI_SUMMARY_UI_UX_BLUEPRINT.md).

**11. How do summaries differ by page?**
By what comes first. Open interest starts with strikes, a stock list with what it holds, fundamentals with performance, then balance sheet, then valuation. A lender gets loan quality and capital, and never debt to equity. Portfolio starts with whether the trade record is complete.

**12. What is the safest order?**
Your A0 to A8, with A0 split so that the frame comes before any AI call, and A7 split because it is the largest. Fixed sentences go live first on each page, AI wording second. Details: [PHASED_IMPLEMENTATION_ROADMAP.md](PHASED_IMPLEMENTATION_ROADMAP.md).

## What you should know before deciding

- **There is no AI in it.** In the trial 20B copied the app's sentences or lost figures, so its code was removed.
- **29 faults were found in existing pages.** Those that would make a summary wrong are fixed. Two others deserve attention: the portfolio Overview loads a picture from an outside site (still there), and a backup of the settings file in `backend/` was not ignored by git (deleted 24 Dec 2026).
- **The app disagrees with itself in places,** for example six limits for debt to equity and five meanings of "IV percentile". Summaries name the one they use.
- **Its own tests show weak forecasting power** for stages, trendlines and OI strikes. Summaries describe and never predict.
- **The nightly job is paused until 23 January 2027,** so some data will be old. Each summary shows its date.
- **The Open interest screenshot arrived after A0a.** For the same moment, 3:23 pm on 24 December, the panel's totals agree with it.

## The documents

| Document | Read it for |
|---|---|
| [PAGE_INVENTORY.md](PAGE_INVENTORY.md) | Every page and its 12 points |
| [PAGE_INTERPRETATION_FRAMEWORK.md](PAGE_INTERPRETATION_FRAMEWORK.md) | What each page can say, with a worked example |
| [EXISTING_ANALYSIS_AND_RULE_AUDIT.md](EXISTING_ANALYSIS_AND_RULE_AUDIT.md) | What exists, what disagrees, the 29 faults |
| [DETERMINISTIC_RULE_CATALOGUE.md](DETERMINISTIC_RULE_CATALOGUE.md) | All 167 rules, for whoever builds them |
| [LLM_INPUT_OUTPUT_CONTRACT.md](LLM_INPUT_OUTPUT_CONTRACT.md) | What the AI gets, returns and may not do |
| [LLM_COST_AND_CACHING_DESIGN.md](LLM_COST_AND_CACHING_DESIGN.md) | Limits, saving, failures, estimates |
| [AI_SUMMARY_UI_UX_BLUEPRINT.md](AI_SUMMARY_UI_UX_BLUEPRINT.md) | Icon, panel, contents by page |
| [DATA_DEPENDENCY_AND_GAP_ANALYSIS.md](DATA_DEPENDENCY_AND_GAP_ANALYSIS.md) | What the data can and cannot support |
| [PHASED_IMPLEMENTATION_ROADMAP.md](PHASED_IMPLEMENTATION_ROADMAP.md) | A0 to A8 |
