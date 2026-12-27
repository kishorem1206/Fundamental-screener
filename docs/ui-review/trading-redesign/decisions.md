# Trading redesign: decisions

Made on 27 Dec 2026 while carrying out `Claude_Trading_UI_Master_Prompt.md`. Presentation and interaction only: no figure, rule, weight, route or saved file changed.

## Where the look applies
- `frontend/src/daylight/trading.css` holds nearly all of it, under `<html data-side="trading">` (the frame) and `<html data-ws="trading">` (the pages). Investing, F&O, Portfolio and the printed reports do not match either, so they keep their look.
- Components used on both sides ask `useSide()`; in Investing they draw what they drew before.
- Light is `data-theme="light"`, dark is no attribute, as before.

## Frame
- Menu 88 px, page name 20 px, corners 8 to 12 px, blue only for what is chosen, green and red only for rise and fall.
- The page is the only thing that scrolls up and down. Column names and the stock's column stay in place.
- Right column 304 px (288 below 1500 px), closable and remembered; a slide-over below 1280 px; a sheet from the bottom on a phone.
- 768 to 999 px: the page's own status goes under its name. A phone on its side: the menu shows pictures only.
- Phone: Opportunities, Technical, Setups, Stage, and More (every other page, the theme and the other sides of the app).

## Moving about
- Section, tabs, chart, opened stock, method and view are Back and Forward steps. Going back returns to the same rows, sort, scroll place and keyboard row.
- A stock opens in one kind of view everywhere (`daylight/StockView.tsx`); Escape closes it.
- The stock drawer opened from a list has a sticky header with the price and its date, and is a Back step too.
- Late answers for a choice already left are dropped.

## Meaning kept
- Elliott's empty main list is a result of the rules and is said to be one. A stock without a valid count shows none and draws none.
- A stage from an open week is marked provisional; a trendline that failed keeps its own status.
- AI, Assumptions and Jobs: the page says what a button will do before it does it. Example questions are sent as soon as chosen, as before; that is now written there.
- Research opens beside the chart; the drawer over the page is the other choice.

## Reaching everything
- Tab rows are real tab rows: arrows, Home and End move, Enter opens. A strip that scrolls sideways can be reached with Tab.
- Small controls on a phone keep their look; the touch area around them is at least 32 px high.
- Greys and the fall colour are a little darker on the light page, for 4.5 to 1 contrast.

## Testing
- `backend/scripts/trading_ui/`: `run.py` (pictures, words, layout, accessibility), `compare.py` (same data as before, by column name, stock and order), `flows.py` (journeys), `exports.py` (files, speed), `audit.py` (groups the faults). They use the bench API, a test user and recorded answers with the clock fixed; anything that would write is refused.
- axe-core 4.10.2 was used from a scratch folder; it is not a dependency of the app.
