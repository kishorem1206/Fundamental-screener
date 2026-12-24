# A0b: the AI wording trial

**Date:** 24 December 2026. **Model:** GPT-OSS 20B on Groq. **Calls:** 10, the number you approved. All are used.

## Result

**The AI wording is not worth switching on.** In the 9 answers that came back, the model either copied the app's own sentences or, when told to use its own words, lost figures and names or changed the meaning. `INSIGHTS_AI` stays `off`, and the panel keeps the fixed sentences.

Ten calls on six page states are a small sample. They show how the model fails. They do not give a reliable pass rate.

## The ten calls

"Copied" counts the answer's sentences that match the app's own word for word.

| # | Page state | Instruction | Tokens in / out | Seconds | Result under the final checks | Copied |
|---|---|---|---|---|---|---|
| 1 | OI change, day | 1 | 1,383 / 479 | 1.4 | Pass | 8 of 8 |
| 2 | Open interest | 1 | 1,067 / 251 | 0.8 | Pass | 4 of 4 |
| 3 | Futures over time | 1 | 976 / 189 | 0.7 | Pass | 3 of 3 |
| 4 | OI change, day | 2 | 1,411 / 353 | 0.9 | Fail: blank names typed as words | 0 of 8 |
| 5 | Multi-strike | 2 | 980 / 160 | 0.7 | Fail: no strike named, and "most active" was invented | 0 of 2 |
| 6 | OI change, 15 minutes | 2 | 1,409 / 449 | 1.0 | Fail: the instrument is not named | 4 of 8 |
| 7 | OI change, day | 3 | 1,549 / 445 | 0.8 | Pass | 8 of 8 |
| 8 | Multi-strike | 3 | 1,118 / 186 | 0.7 | Pass | 2 of 2 |
| 9 | OI change, day | 3, medium effort | not reported | | No answer: Groq rejected the model's JSON | |
| 10 | Option OI over time | 3, medium effort | 1,253 / 1,328 | 2.0 | Fail: "mainly because" became "because" | 2 of 4 |

**Total for the 9 answers:** 11,146 tokens in and 3,840 out, 14,986 together.

- **Instruction 1** is the one in the plan. **Instruction 2** also asked for the model's own words. **Instruction 3** also demanded every name and figure, with an example.
- **Five of ten pass, and all five are exact copies.** No answer was both different and correct.
- **Two checks were added because of what came back.** Calls 6 and 10 passed the first 13 checks. One returned sentence read "The instrument fell during the window, from start to end".

| Added check | Catches |
|---|---|
| 14 | A blank's name typed without braces, a finding's figures left out, or a strike, day or instrument not named |
| Part of 10 | "Mainly because" turned into "because", which makes one reason sound like the only one |

## What else was measured

| Question | Answer |
|---|---|
| Groq's daily limit on this key | **100 requests**, shared with company analyses and the assistant. 25 were left after the last call |
| Tokens a minute | 8,000, so about four or five of these calls |
| Prompt cache | Never used: 0 cached tokens in every answer |
| Speed | 0.7 to 2.0 seconds. The fixed sentences take under a tenth of a second |
| Medium effort | About five times the output tokens, and one of the two answers was unusable |

## The code

The code for the trial (sending, the 14 checks, saved wording and the `INSIGHTS_AI` switch) was removed on 24 December 2026, at your request. A test makes sure that nothing in `backend/app/insights/` can reach a model.

## If it is tried again

Test one page where the fixed sentences read badly, and compare the two texts side by side. A better pass rate alone proves nothing, because copying passes every check.
