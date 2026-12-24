# How the summary looks and where it opens

## In short

- **One button, same place on every page:** at the right end of the page title, next to the existing "i".
- **Icon:** a **speech bubble with lines** and the word "Explain", in place of "!" (your decision, 24 December 2026). The reasons are in section 1.
- **One panel, different contents.** On a page with a chart it opens in a box beside the chart, at the same height, and the chart narrows (your decision, 24 December 2026). On every other page it is a column on the right that starts level with the first box on the left (your decision, 24 December 2026). On the Open interest tabs the left box also ends level with it. On a narrow screen, or in the stock drawer, it opens over the page.
- **Two colours in the panel:** one for headings, one for everything under them (your decision, 24 December 2026).
- **It always says what it covers:** instrument, filters, window and the time of the data.

## 1. The icon

| Option | For | Against |
|---|---|---|
| `!` | What you asked for. Small | Reads as a warning. The assistant already uses "!" for a failed step. Beside "i" the two look like a pair of notices |
| `?` | Common for help | Suggests help on how to use the page, which "i" already gives |
| Spark | Common for AI | Already marks the AI assistant. Also untrue here: most of the text comes from the app |
| **Speech bubble with lines** | Says "in words". Not used elsewhere | One new icon to draw |

**Decided:** the bubble with the word "Explain" on wide screens, and the bubble alone under 1,280 pixels. On Structure, the existing "Explain" button opens a guide. It would be renamed "How to read this".

## 2. Where it goes

The app draws its page frame in three places, so the button is placed three times, from one shared component.

| Frame | File | Position |
|---|---|---|
| Most pages | `frontend/src/daylight/AppFrame.tsx` | In the title pill, right of "About this page" |
| Chart workspace | `frontend/src/pages/technical/chart/ChartTab.tsx` | In the top bar, beside the page note |
| F&O | `frontend/src/pages/fno/FnoApp.tsx` | Beside its own info button |

| Kind of page | Button | Extra entry |
|---|---|---|
| Chart | Top bar | None on the canvas, which stays clear |
| Screener list | Title pill: explains the filtered list | In an opened row: explains that stock |
| Fundamental | Title pill: opens on the part for the current tab | None |
| Table or report | Title pill | None in the PDF |
| Portfolio | Title pill, marked "Written by the app" | None |
| Dashboard (Overview, Daily, Structure) | Title pill: explains the visible section | None |

**No button:** AI Assistant, AI Analysis tab, Accounts, broker settings, Learn, Business models, Bonds, ETFs, Community, Object tree, Data window, Notifications, Help.

**States of the button:** normal · open · small dot when the panel is open and the page has changed since. It never pulses, counts or asks for attention.

## 3. The panel

- **Wide screens:** a column of 380 pixels on the right, or a box beside a single chart. The page becomes narrower and nothing is covered. From 1,800 pixels the app's own right column stays as well; below that it steps aside while the panel is open.
- **Notes above the first box stay in view while you scroll,** such as when option prices were last saved.
- **Under 1,000 pixels:** full width, from the bottom, at most 80% of the height.
- **Opens** with a click or the keyboard on the button. There is no letter shortcut, because typing on the chart starts a symbol search.
- **Closes** with the cross, Escape or the button. Focus goes back to the button. A click on the page does not close it, so you can change a filter and compare.
- **Layer:** drawn at the top of the page, not inside the title bar, which would cut it off. Above the stock drawer, below dialogs.

```text
┌──────────────────────────────────────────────┐
│ Open interest change                    ↻  ✕ │
│ NIFTY · expiry 29 Dec · 24,800–25,800        │
│ Since the previous close, to 24 Dec, 3:29 pm │
├──────────────────────────────────────────────┤
│ The page has changed since this was written. │   only when true
│ [Update]                                     │
├──────────────────────────────────────────────┤
│ OVERVIEW                                     │
│ NIFTY fell 1.03% since the previous close…  ▸│
│                                              │
│ STRIKES                                      │
│ The largest CE additions are at 25,400…     ▸│
│ PE positions of 99.5 lakh shares were…      ▸│
│                                              │
│ CONFLICTING                                  │
│ CE open interest rose 63.4%…, but fell…     ▸│
│                                              │
│ LIMITS                                       │
│ Totals cover the 21 strikes shown, in shares.│
├──────────────────────────────────────────────┤
│ Data: 24 Dec, 3:29 pm · not final            │
│ Written by the app, 3:31 pm · 9 findings     │
└──────────────────────────────────────────────┘
```

**▸ opens the evidence** for one sentence:

```text
│ The largest CE additions are at 25,400 …    ▾│
│   25,400                        +75,99,930   │
│   18.4% of additions, +0.5% from the price   │
│   25,500                        +55,47,165   │
│   25,300                        +53,06,210   │
│   Not the same as the largest total.         │
│   Rule OI_TOP_ADDITIONS_001, version 1       │
```

| Item in the brief | Where |
|---|---|
| Page title, instrument, context | Head, two lines |
| Data timestamp | Foot, always. With "not final" while the market is open |
| Generated time | Foot |
| Saved or new | Foot: "Worded by AI, saved 15:31", "Worded by AI just now", "Written by the app" |
| Data has changed | Strip under the head, with Update |
| Supporting values | Behind ▸ on each sentence |
| Caveats | "Limits", always open, never folded |
| Refresh | ↻ |

## 4. Opening it

1. The panel opens at once with the head and a short loading line.
2. The app's own sentences appear, usually within a second.
3. If AI wording is saved, it is used straight away. If not, the foot says "Improving the wording…".
4. When it arrives, the text changes **once**, only if you have not opened any evidence. Otherwise a "Show AI wording" link appears, so text never changes while you read it.

If AI is off or fails, step 2 is the final state, and it is complete.

**When you change a filter with the panel open,** the head keeps the old context, the strip appears, and nothing is called until you press Update. A live page does not show the strip for every price tick, only when a finding changes class.

## 5. Contents differ by page

| Page | Order of sections | Not shown |
|---|---|---|
| OI change | Strikes · Totals by side · Price and VIX in the window · Short against long window | Largest totals, unless "Show OI" is on |
| Open interest | Largest strikes · How concentrated · PCR against its past | Changes, unless switched on |
| Chart | Move in the range · Trend and averages · Indicators on the chart · Volume · Events in the range | Indicators that are hidden |
| Screener list | What the list holds · Mix of states · Sectors that stand out · Missing data | Any ranking of stocks |
| Screener, one stock | State and why · What is still missing · Timeframes that differ · Where it fails | |
| Trendline Pressure | Distance and status · Touches and volume · Break or failure · Next line | |
| Fundamental | Performance · Balance sheet and cash · Valuation · Changes since last time | Price action |
| Lender | Loan quality · Capital · Returns · Funding growth | Debt to equity, cash conversion |
| Combined Score | Class and why · Gates not passed · What lifts and lowers it · Gaps in the data | Action words |
| Portfolio | Completeness of the record · What drives the result · Concentration · Booked and open, apart | Advice |
| Markets | Breadth · Sectors · Who took part · What is old | Causes |
| Volatility | Against its own past · Against actual movement · Near against far | "Cheap", "expensive" |

Each page sets its order in the registry, not in the component.

## 6. Wording and colour

- Simple sentences of 25 words at most. A term is explained the first time.
- Indian number style, as on the page: lakh, crore, ₹.
- Colour comes from the theme. Green and red stay for price moves only. A conflict or limit is never red.
- Class names appear in quotation marks as the app's label.
- "Hide values" on Portfolio also hides figures in the panel.

## 7. Access

- The panel is announced as a dialog with its title. Sentences are a real list.
- Evidence rows open with Enter and Space and say whether they are open.
- When AI wording replaces the text, screen readers are told once, politely.
- Works in both themes and at 200% zoom. No information by colour alone.

## 8. Parts built in A0a

All in `frontend/src/insights/`: `store.ts` (what the panel knows), `useExplain.ts` (the one line a page adds), `Explain.tsx` (button, panel, evidence) and `insights.css`.

Seen while building:
- On F&O the panel covers the button, because Info stands at the right edge. The strip in the panel shows a change instead of the dot, and Escape or the cross closes it.
- On the chart, below about 1,100 pixels, the button pushes the day's change under the Investing / Trading / F&O switch. No chart page uses it yet. Settle this in A2.
- Stage screener has an "Explain" button of its own that opens a guide. Rename it "How to read this" in A3, as planned for Structure.

| Part | Role |
|---|---|
| `ExplainButton` | Icon, dot, tooltip |
| `ExplainPanel` | Head, strip, sections, foot |
| `Finding` | One sentence and its evidence |
| `useExplain(page, choices)` | Sends choices, holds the states, compares contexts |

Each page adds one line: its page id and its current choices.

**Checked on 24 December 2026:** the Open interest screenshot shows the layout this design was made for, and its totals agree with the panel for the same moment (3:23 pm).
