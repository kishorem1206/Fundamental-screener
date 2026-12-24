# What the AI receives and returns

> **Not in use.** The AI trial showed no gain, and its code was removed on 24 December 2026. This stays as the design, in case it is tried again.

The AI's only job is to word findings the app has already made. This is the contract: what goes in, what must come back, how it is checked, and what is never sent.

## 1. The rule in one line

**The app decides, the AI phrases.** Every figure, class, comparison and link is fixed before the AI is called. If the AI's text fails any check, the app's own sentences are shown instead.

## 2. Two objects, not one

| | Analysis record | Wording request |
|---|---|---|
| Made by | The rules | The app, from the record |
| Holds | Everything: filters, evidence, rule versions, timestamps, limits, links | Finding ids, classes and sentences with blanks |
| Goes to | The panel, and storage | Groq |
| Figures | Yes | None |
| Size | Any | About 2,000 characters |

The brief lists the instrument, filters, timeframe and evidence as parts of the input. They are all in the record and all shown to you. The AI gets only what it needs to write a sentence. This has three benefits:

- **It cannot get a figure wrong,** because it never sees one. It writes `{F2.net}` and the app fills it in.
- **Saved wording is reused more often,** since the same classes give the same request even when the figures move.
- **Less leaves the computer.**

### The analysis record (shortened to one finding)

```json
{
  "page": "fno.oi.change",
  "record_version": 1,
  "method": "1.0",
  "title": "Open interest change",
  "instrument": "NIFTY",
  "head": ["NIFTY · expiry 29 Dec · 24,800–25,800", "Since the previous close, to 24 Dec, 3:29 pm"],
  "scope": "public",
  "filters": {"symbol": "NIFTY", "every": "1m", "mode": "day", "expiries": ["2026-12-29"], "start": null, "end": null, "each": 10, "low": null, "high": null},
  "ctx": {"instrument": "NIFTY", "window": "since the previous close"},
  "data_timestamp": "2026-12-24T15:29:00+05:30",
  "data_time": "24 Dec, 3:29 pm",
  "live": true,
  "made_at": "2026-12-24T15:31:00+05:30",
  "sources": [{"name": "Open interest counts", "as_of": "2026-12-24T15:29:00+05:30", "provisional": true}],
  "findings": [
    {"id": "F2", "rule": "OI_NET_CHANGE_001", "rule_version": 1, "class": "ROSE_USUAL", "part": "overview", "weight": "high", "grade": "C", "about": "CE", "text": "CE open interest rose by 4.02 crore shares (63.4%) across the strikes shown, a usual size this close to expiry.", "limit": "More open positions does not mean more buyers or more sellers.", "against": ["F9"], "values": {"net": "4.02 crore", "pct": "63.4%"}, "words": {"side": "CE"}, "evidence": [{"label": "Open at the start", "value": "6,34,07,165", "note": ""}, {"label": "Added", "value": "+4,13,73,475", "note": ""}, {"label": "Closed", "value": "−11,59,265", "note": ""}, {"label": "Net change", "value": "+4,02,14,210", "note": "+63.4%"}, {"label": "Usual size, up or down", "value": "22 to 84%", "note": "119 past days, 5 to 7 days before expiry"}]}
  ],
  "sections": [{"id": "overview", "title": "Overview", "findings": ["F1", "F2"]}, {"id": "strikes", "title": "Strikes", "findings": ["F3", "F4", "F5", "F6"]}],
  "links": [
    {"kind": "conflicts", "of": ["F2", "F9"]}
  ],
  "means": ["A rise means more positions are open. It does not show who bought and who sold, because every position has both."],
  "limits": [
    "Totals cover the 21 strikes shown, 24,800 to 25,800, in shares. The put-call ratio on the page covers all strikes.",
    "Open interest counts are running figures up to 24 Dec, 3:29 pm. The exchange's final figures can differ.",
    "Minutes of 24 Dec are stored from 12:54 pm.",
    "The share of the top PE strikes is not given: more PE positions were closed than added."
  ],
  "not_said": [{"rule": "OI_PE_CONCENTRATION_001", "part": "share of the top PE strikes", "reason": "more PE positions were closed than added", "missing": false}],
  "allowed_classes": {"F2": ["ROSE_USUAL"]},
  "fingerprint": "b8c8a2382099da89"
}
```

| Field from the brief | In the record |
|---|---|
| Page identity, instrument, filters, timeframe | `page`, `instrument`, `filters`, `ctx` |
| Data timestamp | `data_timestamp`, and one for each source |
| Rule version | on each finding |
| Findings, supporting evidence | `findings`, `evidence` |
| Conflicting evidence | `against`, `links` |
| Data limitations | `limits`, `not_said` |
| Allowed interpretation labels | `allowed_classes` |
| Requested sections | `sections` |

## 3. The wording request

The real example from [PAGE_INTERPRETATION_FRAMEWORK.md](PAGE_INTERPRETATION_FRAMEWORK.md): NIFTY on 24 December 2026, exactly as the code builds it. Nothing is sent while `INSIGHTS_AI` is off.

```json
{
  "page": "fno.oi.change",
  "blanks": ["ctx.instrument", "ctx.window"],
  "findings": [
    {"id": "F1", "kind": "observation", "weight": "high", "class": "FELL", "say": "{ctx.instrument} fell {F1.pct} {ctx.window}, from {F1.start} to {F1.end}."},
    {"id": "F2", "kind": "observation", "weight": "high", "class": "ROSE_USUAL", "say": "CE open interest rose by {F2.net} shares ({F2.pct}) across the strikes shown, a usual size this close to expiry.", "means": "A rise means more positions are open. It does not show who bought and who sold, because every position has both."},
    {"id": "F3", "kind": "observation", "weight": "high", "class": "NAMED_3", "say": "The largest CE additions are at {F3.k1} ({F3.v1} shares), {F3.k2} ({F3.v2}) and {F3.k3} ({F3.v3})."},
    {"id": "F4", "kind": "observation", "weight": "high", "class": "NOTABLE_2", "say": "PE positions of {F4.closed} shares were closed ({F4.pct} of the starting count), most at {F4.k1} and {F4.k2}, above the price.", "means": "Closed positions had a buyer and a seller. The figures do not show which of them wanted to leave."},
    {"id": "F7", "kind": "observation", "weight": "medium", "class": "LITTLE_CHANGED", "say": "PE open interest changed little across the strikes shown: {F7.net_signed} shares, {F7.pct_signed}.", "means": "A rise means more positions are open. It does not show who bought and who sold, because every position has both."},
    {"id": "F8", "kind": "observation", "weight": "medium", "class": "FELL_USUAL", "say": "India VIX fell from {F8.start} to {F8.end}, in the middle half of its past year."},
    {"id": "F9", "kind": "observation", "weight": "medium", "class": "REVERSED_FELL", "say": "CE open interest rose {F9.day_pct} since the previous close, but fell {F9.pct} {F9.short}."}
  ],
  "links": [
    {"kind": "conflicts", "of": ["F2", "F9"]}
  ],
  "sections": ["overview", "observations", "meaning", "conflicts", "watch"]
}
```

| Field | Meaning |
|---|---|
| `say` | The app's own sentence, with blanks |
| `means` | What the finding means, already worded by the rule. The only source for the "meaning" section. Since the trial, the same text is sent once, with the first finding that has it |
| `kind` | `observation`, or `watch` for a date or condition to look at. No rule makes a `watch` yet |
| `weight` | `high`, `medium`. Low findings are not sent |
| `links` | The only pairs that may be joined in a sentence |

**Limits:** 8 findings at most. If a page has more, the rules keep the highest weight, then one from each part of the page. The rest stay in the panel as fixed sentences.

**Blanks** are written without a sign, because the direction word is in the sentence. A blank ending in `_signed` carries its own sign and may not follow "rose" or "fell".

## 4. The instruction sent with it

This is version 1, from the plan. **The code now holds version 3** (it was in `sender.py`, now removed), which also asks for shorter words of its own, every name and at least one figure. [A0B_TRIAL.md](A0B_TRIAL.md) shows what each version returned.

```text
You write short summaries in plain English for a stock-market app. The app has already done the analysis. You only turn its findings into readable sentences.

Rules
1. Use only the findings you are given. Add no other fact, reason, price level, forecast or advice.
2. Never write a digit. Where a figure belongs, copy its blank exactly as given, for example {F1.net}. The app fills the blanks. A blank ending in _signed carries its own plus or minus, so do not put "rose" or "fell" before it.
3. List the ids of the findings each sentence uses in "cites". Every sentence needs at least one.
4. Keep the class of every finding. Do not make it stronger, weaker or more certain. A finding marked INCONCLUSIVE stays inconclusive.
5. Join two findings with "while", "but" or "at the same time" only when a link joins them. Never say that one caused the other.
6. Do not use these words: buy, sell, target, support, resistance, bullish, bearish, will, should, expect, likely, signal, guaranteed, unless they stand inside a finding's own text.
7. Write one idea per sentence, 25 words at most. Explain any market term in a few words the first time.

Sections
overview: two sentences with the main point.
observations: one sentence for each finding with weight "high" or "medium".
meaning: one or two sentences, only from the "means" texts.
conflicts: one sentence for each link of kind "conflicts". Empty if there is none.
watch: one sentence for each finding of kind "watch". Empty if there is none.
```

It is the same for every page, so it can be reused from Groq's prompt cache. Its version is part of the key for saved wording.

## 5. What comes back

A strict schema, enforced by Groq for this model and checked again by the app:

```json
{"type":"object","additionalProperties":false,"required":["overview","observations","meaning","conflicts","watch"],"properties":{"overview":{"$ref":"#/$defs/lines"},"observations":{"$ref":"#/$defs/lines"},"meaning":{"$ref":"#/$defs/lines"},"conflicts":{"$ref":"#/$defs/lines"},"watch":{"$ref":"#/$defs/lines"}},"$defs":{"lines":{"type":"array","items":{"type":"object","additionalProperties":false,"required":["text","cites"],"properties":{"text":{"type":"string"},"cites":{"type":"array","items":{"type":"string"}}}}}}}
```

**A sample answer. It was written by hand for this document. No AI was called.**

```json
{
  "overview": [{"text": "{ctx.instrument} fell {F1.pct} {ctx.window}, from {F1.start} to {F1.end}.", "cites": ["F1"]}, {"text": "CE open interest, the count of positions still open, rose by {F2.net} shares ({F2.pct}), a usual size this close to expiry.", "cites": ["F2"]}],
  "observations": [{"text": "The largest CE additions are at {F3.k1} ({F3.v1} shares), {F3.k2} ({F3.v2}) and {F3.k3} ({F3.v3}).", "cites": ["F3"]}, {"text": "PE positions of {F4.closed} shares were closed ({F4.pct} of the starting count), most at {F4.k1} and {F4.k2}, above the price.", "cites": ["F4"]}, {"text": "PE open interest changed little: {F7.net_signed} shares, {F7.pct_signed}.", "cites": ["F7"]}, {"text": "India VIX fell from {F8.start} to {F8.end}, in the middle half of its past year.", "cites": ["F8"]}],
  "meaning": [{"text": "More positions are open than before. This does not show who bought and who sold.", "cites": ["F2"]}],
  "conflicts": [{"text": "CE open interest rose over the day, but fell by {F9.pct} {F9.short}.", "cites": ["F2", "F9"]}],
  "watch": []
}
```

**What you would read, after the app fills the blanks:**

> NIFTY fell 1.03% since the previous close, from 25,526.00 to 25,263.65. CE open interest, the count of positions still open, rose by 4.02 crore shares (63.4%), a usual size this close to expiry.
>
> - The largest CE additions are at 25,400 (76.0 lakh shares), 25,500 (55.5 lakh) and 25,300 (53.1 lakh).
> - PE positions of 99.5 lakh shares were closed (11.9% of the starting count), most at 25,500 and 25,400, above the price.
> - PE open interest changed little: −5.4 lakh shares, −0.6%.
> - India VIX fell from 13.07 to 12.49, in the middle half of its past year.
>
> **What this means.** More positions are open than before. This does not show who bought and who sold.
>
> **Conflicting.** CE open interest rose over the day, but fell by 5.6% in the last 15 minutes.

### Which sections the AI writes

| Section in the brief | Written by | Why |
|---|---|---|
| Overview | AI, else fixed | Choosing and joining the main points is where wording helps |
| Key observations | AI, else fixed | Same |
| What the data indicates | AI, only from `means` | It may rephrase, not add |
| Supporting evidence | **Always fixed** | Figures and rule ids must be exact |
| Conflicting signals | AI, only from `links` | |
| What to watch | AI, only from `watch` findings | Dates and conditions, never a forecast |
| Data limitations | **Always fixed** | Must never be softened or dropped |

## 6. Checks before anything is shown

Run in this order. One failure rejects the whole answer.

| # | Check | Catches |
|---|---|---|
| 1 | Matches the schema; no section missing or added | Broken output |
| 2 | Every blank exists in the request | Invented figures |
| 3 | Every blank belongs to a finding the sentence cites | A figure moved to the wrong claim |
| 4 | No digit outside a blank. Fixed names such as "RSI 14" are listed | Typed-in numbers, levels, dates |
| 5 | Every cited id exists; every sentence has one | Unsupported claims |
| 6 | Direction words match the class ("rose" with ROSE) | Reversed meaning |
| 7 | No sign word before a `_signed` blank | "Fell −1.03%" |
| 8 | None of the banned words, unless the cited finding contains it | Advice, forecasts, support and resistance |
| 9 | "While", "but", "at the same time" only across a supplied link, or where the one finding cited says it itself | Invented relationships |
| 10 | No "because", "due to", "led to", "caused" unless the finding gives that same reason. "Mainly" may not be dropped | Invented causes, and one reason presented as the only one |
| 11 | INCONCLUSIVE and TOO_FEW keep their wording: "no clear reading", "too few" | False confidence |
| 12 | Every `high` finding is cited at least once | Dropped bad news |
| 13 | 25 words a sentence, 12 sentences in all | Length |
| 14 | No blank's name typed without braces; a finding's figures and its strike, day or instrument are kept (overview and observations) | Sentences that say nothing exact |

**Then:** one retry, with the failed check named. If that fails too, the fixed sentences are shown and the reason is recorded. Text that failed is never shown.

**What the checks cannot catch:** a sentence that uses the right blank and direction but shifts the emphasis. That is why "meaning" may use only supplied text, and why A0 includes a test read by you.

## 7. What the AI must never decide

| Never | Held by |
|---|---|
| Calculate or change a figure | It sees none (checks 2, 4) |
| Choose or change a class | Check 6 and 11 |
| Set a threshold or say what is "usual" | Only in `say` |
| Find a pattern not in the list | Check 5 |
| Fill in missing data | Limits are fixed text |
| Say what comes next | Check 8 |
| Name support, resistance or a target | Check 8 |
| Suggest buying, selling or holding | Check 8 |
| Say one thing confirms or causes another | Checks 9, 10 |
| Use knowledge of its own about a company or the market | Checks 4, 5. Names are blanks, so it is not told which company it is |

## 8. Private data

**Decided on 24 December 2026: nothing from these pages goes to Groq.** Their summaries use fixed sentences only, and the panel says "Written by the app".

| Page or field | Why private |
|---|---|
| All Portfolio pages | Holdings, amounts, results |
| F&O Positions, Orders, Drafts | Real or planned trades |
| Plan a trade | Capital and quantity |
| Watchlist names, "held" marks in the results calendar | Show interest or ownership |
| Typed reasons, notes and ideas | Your words |
| Accounts, broker settings | Names, keys. No button at all |

**Never sent from any page:** your name, email or account ids, and text written by others (headlines, filings, Screener's company text), which could also carry instructions to the AI.

A rule marked "Fixed text only" in the catalogue is blocked in code from entering a request, not only by convention.

## 9. Model settings

| Setting | Value | Reason |
|---|---|---|
| Model | GPT-OSS 20B on Groq | Your choice |
| Other models | None. No 120B, no local Llama | Your choice, and the checks are tuned to one model |
| Output | Strict schema | Supported for this model in Groq's documentation |
| Effort | Low | Rewording needs little reasoning, and reasoning uses tokens |
| Most output | about 1,200 to 1,500 tokens, set in the pilot | Too low cuts off the answer |
| Temperature | As the app uses today, 0.1 | Repeatable |
| Wait | 20 seconds | The fixed sentences are already on screen |

## 10. What the trial showed

Ten calls were made on 24 December 2026. **The model did not write anything that was both different from the app's sentences and correct,** so the feature uses fixed sentences only and `INSIGHTS_AI` is off. Results: [A0B_TRIAL.md](A0B_TRIAL.md).
