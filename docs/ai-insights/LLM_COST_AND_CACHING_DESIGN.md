# Keeping AI calls and tokens low

> **Not in use.** The AI trial showed no gain, and its code was removed on 24 December 2026. This stays as the design, in case it is tried again.

Each figure here is marked **measured** (from our logs, database or code), **published** (Groq's pages, read on 24 December 2026) or **estimate**.

## In short

- **All findings are made on your computer.** Opening a page, changing a filter, switching a tab or moving a slider never calls Groq.
- **Only a click can cause a call,** and only when the same set of findings has not been worded before.
- **Expected use:** about 12 calls a day at first and 6 later, or about 23,000 and 12,000 tokens (estimate).
- **A daily cap** of 40 calls and 100,000 tokens is suggested, so company analyses keep their share. At the cap, the app's own sentences are shown.
- **If Groq is down, nothing breaks.** The findings are already on screen.

## 1. The limits we have to work with

Groq's own pages do not agree, so no quota is assumed.

| Source | Requests a minute | Requests a day | Tokens a minute | Tokens a day |
|---|---|---|---|---|
| Published, rate-limit page, GPT-OSS 20B | 10 | 100 | 8,000 | 200,000 |
| Published, another copy of the page | 30 | 1,000 | 8,000 | 200,000 |
| Published, models page (developer plan) | 1,000 | | 250,000 | |
| Measured, our notes from real use | | | 8,000 | 200,000 |

**The limit is 100 requests a day,** as the design assumed. Groq's own reply headers gave it on 24 December 2026, with 8,000 tokens a minute. No prompt caching was seen. Limits are for the whole account, so they are shared with company analyses, the assistant and AI range.

**What else counts (published):**
- The input and the most output asked for are both reserved at the start, so a high output limit wastes allowance.
- Tokens read from Groq's prompt cache do not count towards the limits.
- Headers: `x-ratelimit-remaining-requests` is per day, `x-ratelimit-remaining-tokens` is per minute, and `retry-after` comes with a refusal.

Sources: [rate limits](https://console.groq.com/docs/rate-limits), [structured outputs](https://console.groq.com/docs/structured-outputs), [prompt caching](https://console.groq.com/docs/prompt-caching), [reasoning](https://console.groq.com/docs/reasoning).

## 2. What happens on a click

1. The browser sends its choices (page, instrument, filters, window). No figures.
2. The server reads the same stored data again and runs the rules.
3. **The fixed sentences appear at once.** No call has been made.
4. The server looks for saved wording for this set of findings. If found, it fills in today's figures and shows it.
5. If not found, it checks the daily cap and the current Groq limits, then makes one call.
6. The answer is checked and saved, and replaces the fixed text. If it fails twice, the fixed text stays.

Closing and opening the panel again repeats steps 1 to 4 only.

## 3. Two things are saved, with two keys

| | Wording | Analysis record |
|---|---|---|
| Key made of | Page · output schema version · each finding's rule, version, class and links · prompt version · model | User scope · page · instrument · timeframe · filters · data timestamp · hash of the findings |
| Holds | Sentences with blanks | Figures, evidence, limits |
| Kept | 90 days | 1 day |
| Reused when | The same findings appear again, on any stock or day | The same page state is opened again |
| Private pages | Never made | Under the user's own scope |

**How this differs from the key in the brief.** The brief puts the instrument, filters and data snapshot into one key. That is right for the figures and wasteful for the words. "CE rose by a usual amount, PE by less, three strikes hold a usual share" needs the same sentence at 25,263 as at 25,410. So every part of the brief's key is still used, split between the two: the record is exact to the snapshot, and the words follow the findings. Nothing old can be shown as new, because figures are always filled from the current record.

**Saved wording carries no user, no stock name and no figure,** so it can be shared safely between accounts.

**Where:** Redis, through the existing helpers in `backend/app/infrastructure/redis/client.py`. If Redis is empty or off, the result is a miss, not an error. No new table is needed in A0.

### How often wording repeats (measured)

| Page | Cases | Different sets of findings |
|---|---|---|
| Open interest, NIFTY closes | 498 days | 83 |
| Bollinger, daily | 2,624 stocks | 105 |
| Trendlines, daily | 2,389 stocks | 57 |
| RSI, daily | 2,624 | 27 |
| Stages | 2,618 | 24 |
| MACD, daily | 2,624 | 11 |
| One stock across four pages together | 2,618 | 928 |

For Open interest, new wording was needed on 39, 15, 9, 11 and 9% of days in each successive hundred. **The last row is a warning:** putting four pages in one request makes reuse much rarer, so requests stay at one page or one section.

## 4. When wording is made again

| Event | New call? |
|---|---|
| A price moves and no class changes | No. The figures are refilled |
| A class changes (usual to larger than usual) | Only if that set is new |
| You change filters, window or expiry | Only if the findings differ and the set is new |
| The page redraws, a tab is switched, the panel is reopened | No |
| A rule's version changes | Yes, for sets that include it |
| The prompt or the schema changes | Yes, on the next click for each set |
| The model changes | Only if you choose to clear |
| You press Refresh | Findings are always made again. Words only if the set is new |
| You press "Write it differently" | Yes, one call, counted in the cap |

To stop flicker at the edges, a class changes back only after passing the limit by a tenth of its distance.

## 5. One request or several?

| Question in the brief | Answer |
|---|---|
| One request per page and snapshot? | Yes. At most 8 findings |
| Combine related sections? | Yes inside a page. No across pages (table above) |
| One page summary for several tabs? | Yes for Full analysis: findings are made once, grouped in three parts (performance, balance sheet and cash, valuation and risks), and each tab opens on its own part. No for Open interest: each tab shows different data |
| Make summaries in the background? | No. They would use the allowance for pages nobody opens. The nightly job stays free of AI calls for this feature |
| Enforce token budgets? | Yes, before the call: count the request's characters, refuse above 1,600 tokens |
| Shorten large payloads? | In steps: drop `medium` findings that repeat a `high` one, then `means` texts, then the lowest `medium`. Never drop a conflict or a limit |

**Never sent:** price histories, chains, tables of stocks. A list of 2,600 rows becomes three findings.

## 6. Tokens per call

Characters are measured from the sample files. Tokens are estimated at 3 to 4 characters each, because no counter for this model is installed.

| Part | Characters (measured) | Tokens (estimate) |
|---|---|---|
| Instruction | 1,494 | 370–500 |
| Schema | 521 | 130–170 |
| Open interest request, 8 findings | 1,874 | 470–620 |
| Fundamentals request, 8 findings | 1,617 | 400–540 |
| **Input, Open interest** | **3,889** | **970–1,300** |
| Visible answer | 1,118 | 280–370 |
| Hidden reasoning at low effort | unknown | 300–600 assumed |
| **Whole call** | | **1,550–2,270** |

For comparison (measured): the company analysis text on the same model used 2,089 tokens on average over 131 runs, at most 4,821, and took 3.2 seconds.

With about 1,300 in and 1,200 to 1,500 reserved for output, 8,000 tokens a minute allows **2 to 3 calls a minute**. One person clicking will rarely reach that.

## 7. Calls per day

Measured use from 6 November to 24 December: 23 active days, one user, with most time in Technical (1.7 hours in all) and Portfolio (1.0 hour, no AI calls). The click counts below are assumptions.

| | Clicks a day | Need new wording | With 15% retries | Tokens |
|---|---|---|---|---|
| Light, first month | 10 | 4 | 5 | 9,000 |
| **Normal, first month** | **25** | **10** | **12** | **23,000** |
| Normal, later | 25 | 5 | 6 | 12,000 |
| Heavy, first month | 60 | 24 | 28 | 55,000 |
| Heavy, later | 60 | 12 | 14 | 28,000 |

New wording is assumed at 40% of clicks in the first month and 20% after, from the Open interest measurement. All are estimates until A0 counts real use.

**Beside company analyses (measured):** the busiest day had 19 analyses and used 38,554 tokens. With the heavy case above, the total is about 94,000 of 200,000 tokens a day.

**Money:** on Groq's free plan these calls cost nothing. The limit is the allowance.

## 8. Budget and queue

| Guard | Suggested | Note |
|---|---|---|
| Calls a day for this feature | 40 | Your choice. Leaves 60 of the smallest quota |
| Tokens a day | 100,000 | Your choice. Half the measured limit |
| At once | 1 | The endpoint takes a place in the existing Groq queue, which today serves only company analyses |
| Same request twice at the same moment | 1 call | The second waits for the first |
| Refresh | Once every 30 seconds for the same page state | |
| One user | The same cap, until there is more than one user | |

Every call is counted through the existing hook for observers in `backend/app/llm/client.py`: page, rule set, tokens in and out, time, check result. Counts only, no text.

## 9. When something goes wrong

In every case the fixed sentences are already on screen.

| Case | What the app does | What you see |
|---|---|---|
| Rate limit, short wait | Waits up to 5 seconds if `retry-after` allows, once | "Written by the app" |
| Rate limit for the day | No more calls until the limit resets | "Today's AI allowance is used. The findings below are complete" |
| Our own cap | Same | "Today's limit for AI wording is reached" |
| Request too long | Shortened in steps, then fixed text | Nothing special |
| No answer in 20 seconds | Stops | "Written by the app" |
| Bad output | One retry with the reason, then fixed text. The set is not tried again for a day | "Written by the app" |
| Groq is down | No retry for 10 minutes | "AI wording is not available now" |
| No data | No call. States what is missing | "Nothing to explain: …" |
| Old data | Findings carry their date | "Data is from 21 December" |
| Saved wording exists | Used, whatever Groq's state | Normal |
| Redis is off | Fixed text and at most one call per click | Normal |

An error here can never reach the page itself: the panel loads on its own, and the page does not wait for it.

## 10. What A0 must measure

1. The true limits, from the reply headers.
2. Real tokens in, out and in reasoning, for 30 stored cases.
3. The share of answers that pass on the first and second try.
4. Whether Groq's prompt cache applies to an instruction this short. Its minimum length is not stated clearly.
5. How often saved wording is reused, over two weeks.
