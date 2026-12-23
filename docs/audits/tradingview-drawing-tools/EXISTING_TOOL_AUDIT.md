# Existing tool audit

The state found before this work (87 tools), and the state after it (89). Every row was exercised in a browser, not judged from
its icon: draw, select, move, edit a point, restyle, settings, undo, save, reload, delete (see
[IMPLEMENTATION_QA.md](IMPLEMENTATION_QA.md)). An earlier audit against TradingView's help pages, tool by tool, is in
[docs/development/TRADINGVIEW_DRAWING_PARITY_AUDIT.md](../../development/TRADINGVIEW_DRAWING_PARITY_AUDIT.md) (7 December).

Classes, from the brief: 1 fully functional · 2 functional but incomplete · 3 interface only or partial · 4 incorrect interaction ·
5 missing settings · 6 missing persistence · 7 broken or redundant · 8 not in the app.

The class covers the tool itself. What **every** tool lacked is listed once, here:

- no templates, and the last style was not remembered;
- no clone, copy or paste; no selection of several drawings; no groups or names;
- no axis highlight for the selected drawing;
- no visibility by ranges of intervals;
- of two overlapping drawings, a click took the one behind;
- drawings hidden with Hide could still be clicked;
- two quick edits could end in a refused save.

"Shared changes" in the tables means the tool gained these. "Not shown" means the video skips the tool; it was compared with
the earlier audit instead.

## Shared parts

| Part | Before | Class before | Class now |
|---|---|---|---|
| Toolbar | Twelve buttons; the other tools only behind a right-click or long press | 2 | 1 |
| Selected-drawing menu | A docked bar and a second small menu, overlapping in function | 7 (redundant) | 1 |
| Settings dialog | Good per-tool tabs; no name, templates, moving, interval ranges | 5 | 1 |
| Object tree | List with lock, hide, delete, up, down | 2 | 1 |
| Eraser, magnet, stay in drawing mode, lock all, remove, alerts, undo and redo | Working | 1 | 1 |
| Hide | Hid drawings, but they could still be clicked | 4 | 1 |
| Zoom out | Not back to the earlier view | 4 | 1 |
| Crosshair settings | Mode only | 5 | 1 |
| Favourites | None | 8 | 1 |
| Saving | Per user and stock with a version check; long strokes and quick edits refused | 6 | 1 |

## Tools

### Lines

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Trendline | 4:23 | 2 clicks | Style, Text, Coordinates, Visibility | 5 | Text above, below or on the line could not be chosen; stats hidden on hover | Both added; shared changes | 1 |
| Ray | 24:00 | 2 clicks | Style, Text, Coordinates, Visibility | 5 | Text above, below or on the line could not be chosen; stats hidden on hover | Both added; shared changes | 1 |
| Info line | 24:25 | 2 clicks | Style, Text, Coordinates, Visibility | 5 | Text above, below or on the line could not be chosen | Added; shared changes | 1 |
| Extended line | 24:34 | 2 clicks | Style, Text, Coordinates, Visibility | 5 | Text above, below or on the line could not be chosen; stats hidden on hover | Both added; shared changes | 1 |
| Trend angle | 24:34 | 2 clicks | Style, Text, Coordinates, Visibility | 5 | Text above, below or on the line could not be chosen; stats hidden on hover | Both added; shared changes | 1 |
| Horizontal line | 24:42 | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Horizontal ray | 25:20 | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Vertical line | 25:35 | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Crossline | 25:35 | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Channels

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Parallel channel | 25:51 | 3 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Regression trend | 26:46 | 2 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Flat top/bottom | 27:35 | 3 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Disjoint channel | 28:29 | 3 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Fibonacci

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Fib retracement | 30:07 | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Trend-based fib extension | 31:50 | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fib channel | not shown | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fib time zone | not shown | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fib speed resistance fan | not shown | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Trend-based fib time | not shown | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fib circles | 32:59 | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fib spiral | 33:07 | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fib speed resistance arcs | not shown | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fib wedge | not shown | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Pitchfan | not shown | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Shapes

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Rectangle | 34:35 | 2 clicks | Style, Text, Coordinates, Visibility | 4, 5 | Only its edge could be clicked; text placed left, centre, right only | Click inside; text top, middle, bottom too | 1 |
| Rotated rectangle | 36:58 | 3 clicks | Style, Coordinates, Visibility | 4 | Only its edge could be clicked | Click inside | 1 |
| Path | 36:02 | clicks, double-click ends | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Circle | 35:54 | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Ellipse | 35:54 | 2 clicks | Style, Coordinates, Visibility | 4 | Only its edge could be clicked. Two points, the video shows four | Click inside; still two points | 2 |
| Polyline | not shown | clicks, double-click ends | Style, Coordinates, Visibility | 4 | Only its edge could be clicked | Click inside when closed and filled | 1 |
| Triangle | 36:58 | 3 clicks | Style, Coordinates, Visibility | 4 | Only its edge could be clicked | Click inside | 1 |
| Arc | not shown | 3 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Curve | not shown | 3 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Double curve | not shown | 4 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Brushes

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Brush | 33:31 | press and draw | Style, Coordinates, Visibility | 4, 6 | Angular line; a stroke of more than 500 points was refused on save and vanished | Smooth; thinned before saving | 1 |
| Highlighter | 34:19 | press and draw | Style, Coordinates, Visibility | 4, 6 | As the brush | As the brush | 1 |

### Arrows

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Arrow marker | not shown | 2 clicks | Style, Text, Coordinates, Visibility | 5 | Text above, below or on the line could not be chosen; stats hidden on hover | Both added; shared changes | 1 |
| Arrow | 23:37 | 2 clicks | Style, Text, Coordinates, Visibility | 5 | Text above, below or on the line could not be chosen; stats hidden on hover | Both added; shared changes | 1 |
| Arrow mark up | not shown | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Arrow mark down | not shown | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Text and notes

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Text | 36:58 | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Anchored text | 37:14 | 1 click | Style, Text, Coordinates, Visibility | 8 | Not in the app | New | 1 |
| Anchored note | 37:45 | 1 click | Style, Text, Coordinates, Visibility | 8 | Not in the app | New | 1 |
| Note | 37:45 | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Price note | not shown | 2 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Pin | not shown | 1 click | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Table | not shown | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Callout | not shown | 2 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Comment | not shown | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Price label | not shown | 1 click | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Signpost | 37:45 | 2 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Flag mark | not shown | 1 click | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Content

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Image | 39:44 | 2 clicks | Style, Coordinates, Visibility | 2 | File chooser only; no paste | Unchanged: open (G28) | 2 |
| Idea (private note) | 38:34 | 1 click | Style, Coordinates, Visibility | 1 | A private note, by decision | Shared changes | 1 |

### Pitchforks

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Pitchfork | 32:21 | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Schiff pitchfork | not shown | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Modified Schiff pitchfork | not shown | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Inside pitchfork | not shown | 3 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Gann

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Gann box | 32:43 | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Gann square fixed | not shown | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Gann square | 32:51 | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Gann fan | not shown | 2 clicks | Style, Levels, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Patterns

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| XABCD pattern | 40:25 | 5 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Cypher pattern | not shown | 5 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| ABCD pattern | not shown | 4 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Triangle pattern | not shown | 4 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Three drives pattern | not shown | 7 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Head and shoulders | not shown | 7 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Elliott waves

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Elliott impulse wave (12345) | not shown | 6 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Elliott correction wave (ABC) | not shown | 4 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Elliott triangle wave (ABCDE) | not shown | 6 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Elliott double combo wave (WXY) | not shown | 4 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Elliott triple combo wave (WXYXZ) | not shown | 6 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Cycles

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Cyclic lines | 40:41 | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Time cycles | 40:56 | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Sine line | 41:04 | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Forecasting

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Long position | 41:20 | 1 click | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Short position | 42:07 | 1 click | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Forecast | 42:49 | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Bars pattern | not shown | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Ghost feed | not shown | clicks, double-click ends | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Sector | 43:50 | 3 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Volume-based

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Anchored VWAP | 28:45 | 1 click | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Fixed range volume profile | 43:58 | 2 clicks | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Anchored volume profile | not shown | 1 click | Style, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |

### Measurers

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Price range | 43:13 | 2 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Date range | 43:13 | 2 clicks | Style, Text, Coordinates, Visibility | 1 | Worked as documented | Shared changes | 1 |
| Date and price range | 43:20 | 2 clicks | Style, Text, Coordinates, Visibility | 2 | The only ruler, and it left a saved drawing | Kept as a saved tool; a ruler that leaves nothing is separate | 1 |

### Emoji and icons

| Tool | Video | Placement | Settings tabs | Class before | Finding before | Now | Class now |
|---|---|---|---|---|---|---|---|
| Emoji and icons | 44:37 | 1 click | Style, Coordinates, Visibility | 2 | Size from the bar; no rotation or scaling by handles | Unchanged: open (G27) | 2 |
