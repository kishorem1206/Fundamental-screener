# What the AI receives and returns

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
  "instrument": "NIFTY",
  "scope": "public",
  "filters": {"expiries": ["2026-12-29"], "strikes": [24750, 25750], "strike_step": 50, "range": "full_day", "show_oi": false},
  "window": {"from": "2026-12-23 close", "to": "2026-12-24 15:29", "base": "previous_close"},
  "data_timestamp": "2026-12-24T15:29:00+05:30",
  "sources": [
    {"name": "NSE option chain, saved by the minute", "as_of": "2026-12-24T15:29:00+05:30", "state": "PROVISIONAL"}
  ],
  "findings": [
    {"id": "F2", "rule": "OI_NET_CHANGE_001", "rule_version": 1, "kind": "observation", "weight": "high", "class": "ROSE_USUAL", "grade": "C", "evidence": {"side": "CE", "start": 55761605, "net": 37273415, "pct": 66.8, "usual_range_pct": [30, 92], "past_cases": 215}, "text": "CE open interest rose by 3.73 crore (66.8%) across the strikes shown, a usual size this close to expiry.", "limit": "More open contracts does not mean more buyers or more sellers.", "against": ["F7"]}
  ],
  "links": [
    {"kind": "conflicts", "of": ["F2", "F7"]}
  ],
  "not_said": [
    {"rule": "OI_NET_CHANGE_001", "part": "size of the last 15 minutes", "reason": "needs 60 recorded sessions, 1 stored"}
  ],
  "limits": ["Saved minutes begin at 12:54 on 24 December 2026.", "The put-call ratio covers all strikes; the totals cover the strikes shown."],
  "allowed_classes": {"F2": ["ROSE_USUAL"]},
  "sections": ["overview", "observations", "meaning", "conflicts", "watch"]
}
```

| Field from the brief | In the record |
|---|---|
| Page identity, instrument, filters, timeframe | `page`, `instrument`, `filters`, `window` |
| Data timestamp | `data_timestamp`, and one for each source |
| Rule version | on each finding |
| Findings, supporting evidence | `findings`, `evidence` |
| Conflicting evidence | `against`, `links` |
| Data limitations | `limits`, `not_said` |
| Allowed interpretation labels | `allowed_classes` |
| Requested sections | `sections` |

## 3. The wording request

The real example from [PAGE_INTERPRETATION_FRAMEWORK.md](PAGE_INTERPRETATION_FRAMEWORK.md): NIFTY on 24 December 2026.

```json
{
  "page": "fno.oi.change",
  "blanks": ["ctx.instrument", "ctx.window", "ctx.expiry"],
  "findings": [
    {"id": "F1", "kind": "context", "weight": "high", "class": "FELL", "say": "{ctx.instrument} fell {F1.pct} {ctx.window}, from {F1.start} to {F1.end}."},
    {"id": "F2", "kind": "observation", "weight": "high", "class": "ROSE_USUAL", "say": "CE open interest rose by {F2.net} ({F2.pct}) across the strikes shown, a usual size this close to expiry.", "means": "More CE contracts are open. This does not show who bought and who sold."},
    {"id": "F3", "kind": "observation", "weight": "medium", "class": "ROSE_SMALLER_THAN_USUAL", "say": "PE open interest rose by only {F3.net} ({F3.pct}), less than usual this close to expiry."},
    {"id": "F4", "kind": "observation", "weight": "high", "class": "BOTH_ROSE_CE_MORE", "say": "Both sides rose, and CE rose far more."},
    {"id": "F5", "kind": "observation", "weight": "high", "class": "NAMED", "say": "The largest CE additions are at {F5.k1} ({F5.v1}), {F5.k2} ({F5.v2}) and {F5.k3} ({F5.v3}). Together they are {F5.share} of all CE additions, a usual share."},
    {"id": "F6", "kind": "observation", "weight": "medium", "class": "NOTABLE", "say": "{F6.closed} PE contracts were closed ({F6.pct} of the starting count), most at {F6.k1} and {F6.k2}, which are above the price.", "means": "Positions ended at these strikes. It does not show which side wanted to leave."},
    {"id": "F7", "kind": "observation", "weight": "medium", "class": "REVERSED", "say": "In the last {F7.window} CE open interest fell by {F7.pct}, the opposite of the day.", "means": "Some positions are closed near the end of a day."},
    {"id": "F8", "kind": "observation", "weight": "medium", "class": "LOW", "say": "The put-call ratio over all strikes is {F8.pcr}, just below its usual range this close to expiry."}
  ],
  "links": [
    {"kind": "together", "of": ["F1", "F4"]},
    {"kind": "conflicts", "of": ["F2", "F7"]}
  ],
  "sections": ["overview", "observations", "meaning", "conflicts", "watch"]
}
```

| Field | Meaning |
|---|---|
| `say` | The app's own sentence, with blanks |
| `means` | What the finding means, already worded by the rule. The only source for the "meaning" section |
| `kind` | `context`, `observation` or `watch` |
| `weight` | `high`, `medium`. Low findings are not sent |
| `links` | The only pairs that may be joined in a sentence |

**Limits:** 8 findings at most. If a page has more, the rules keep the highest weight, then one from each part of the page. The rest stay in the panel as fixed sentences.

**Blanks** are written without a sign, because the direction word is in the sentence. A blank ending in `_signed` carries its own sign and may not follow "rose" or "fell".

## 4. The instruction sent with it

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
  "overview": [
    {"text": "{ctx.instrument} fell {F1.pct} {ctx.window}, from {F1.start} to {F1.end}.", "cites": ["F1"]},
    {"text": "At the same time open interest, the number of contracts still open, rose on both sides, and far more in CE.", "cites": ["F1", "F4"]}
  ],
  "observations": [
    {"text": "CE open interest rose by {F2.net} ({F2.pct}), a usual size this close to expiry.", "cites": ["F2"]},
    {"text": "The largest CE additions are at {F5.k1} ({F5.v1}), {F5.k2} ({F5.v2}) and {F5.k3} ({F5.v3}).", "cites": ["F5"]},
    {"text": "PE open interest rose by only {F3.net} ({F3.pct}), less than usual.", "cites": ["F3"]},
    {"text": "{F6.closed} PE contracts were closed, most at {F6.k1} and {F6.k2}, which are above the price.", "cites": ["F6"]},
    {"text": "The put-call ratio, which compares open PE and CE contracts, is {F8.pcr} over all strikes, just below its usual range.", "cites": ["F8"]}
  ],
  "meaning": [
    {"text": "More CE contracts are open than before, but this does not show who bought and who sold.", "cites": ["F2"]}
  ],
  "conflicts": [
    {"text": "CE open interest rose over the day, but fell by {F7.pct} in the last {F7.window}.", "cites": ["F2", "F7"]}
  ],
  "watch": []
}
```

**What you would read, after the app fills the blanks:**

> NIFTY fell 1.03% since the previous close, from 25,526.00 to 25,263.65. At the same time open interest, the number of contracts still open, rose on both sides, and far more in CE.
>
> - CE open interest rose by 3.73 crore (66.8%), a usual size this close to expiry.
> - The largest CE additions are at 25,400 (76.6 lakh), 25,500 (54.9 lakh) and 25,300 (52.4 lakh).
> - PE open interest rose by only 11.5 lakh (1.4%), less than usual.
> - 86.1 lakh PE contracts were closed, most at 25,500 and 25,400, which are above the price.
> - The put-call ratio, which compares open PE and CE contracts, is 0.66 over all strikes, just below its usual range.
>
> **What this means.** More CE contracts are open than before, but this does not show who bought and who sold.
>
> **Conflicting.** CE open interest rose over the day, but fell by 6.9% in the last 15 minutes.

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
| 9 | "While", "but", "at the same time" only across a supplied link | Invented relationships |
| 10 | No "because", "due to", "led to", "caused" unless in the finding | Invented causes |
| 11 | INCONCLUSIVE and TOO_FEW keep their wording: "no clear reading", "too few" | False confidence |
| 12 | Every `high` finding is cited at least once | Dropped bad news |
| 13 | 25 words a sentence, 12 sentences in all | Length |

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

## 10. Not proven yet

Whether 20B follows the blanks reliably has not been tested, because this audit made no AI calls. A0 starts with a small trial on about 30 stored cases. **If fewer than 9 in 10 answers pass the checks within one retry, the feature should ship with fixed sentences only.** They already carry every finding. The AI adds flow, not facts.
