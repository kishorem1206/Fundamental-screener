# Video reference inventory

Reference: "How To Use TradingView Drawing Tools", Trade Brigade, https://youtu.be/W-_b0wuRahs, 50 min 57 s.

## What was inspected, and what was not

| Evidence | Coverage | What it is good for |
|---|---|---|
| Transcript (385 timed segments) | **All of it**, 0:00–50:57, read in full | What each tool does, in the presenter's words; every timestamp below |
| Seek-bar previews (160 × 90 pixels, one every 10 s) | The **whole timeline**, viewed as contact sheets | Which menu or dialog is open, where bars sit, the axis highlights; **text in them cannot be read** |
| Sharp 1080p frames (29) | **0:00 to about 0:56 only** | Toolbar order, cursor menu |

The video was **not** watched in full at readable quality: the player stops feeding the automated browser after about the
first minute, and that was not worked around. Menu wording, exact colours and pixel sizes after 0:56 come from the
transcript, not from reading the screen. Where the transcript does not say something, this document says "not stated".
Behaviour the presenter gets wrong or is unsure of is marked.

"Before" is the app before this work; "Now" is after it. Gap numbers refer to [FEATURE_GAP_MATRIX.md](FEATURE_GAP_MATRIX.md).

## 1. The toolbar and its order (0:00–4:23, 45:41–50:28)

Left side, top to bottom: cursor, trend line tools, Gann and Fibonacci, brush and shapes, text and notes, patterns,
prediction and measurement, icons; then measure, zoom; then magnet, stay in drawing mode, lock all, hide all; then
remove; the favourites star at the bottom left. Each group button shows the tool used last; a small arrow on it opens the
list (3:52). An active tool is highlighted (4:23).

| Time | Feature | How it is used | Settings, appearance | Before | Now |
|---|---|---|---|---|---|
| 0:23–1:04 | Cursors: cross, dot, arrow | Pick from the first button's list | Arrow has no crosshair lines, only axis labels | Same three, plus demonstration | Same |
| 1:04, 13:48 | Eraser | Pick it, click a drawing | | Yes | Yes |
| 1:12–3:03 | Crosshair look | Chart settings, Appearance | Colour with opacity, thickness, solid / dashed / dotted; "Apply defaults" resets the whole window | Free / snap / hidden only | G01 |
| 3:03–3:44 | Auto scale | "Auto" button, or drag the price axis to leave it | | Yes | Yes |
| 45:41 | Measure (ruler) | Click, click; the next click clears it | Nothing stays on the chart | Left a saved drawing | G02 |
| 45:58 | Zoom | Box to zoom in; zoom out returns to exactly the earlier view | | Zoom out only widened | G03 |
| 46:20–47:15 | Magnet | Strong: always the nearest open, high, low or close. Weak: only when near | | Yes, plus snapping to indicators | Yes |
| 47:15 | Stay in drawing mode | Tool stays until the cursor is picked | | Yes | Yes |
| 47:52 | Lock all | Nothing can be moved; does not show in the object tree | | Yes | Yes |
| 48:16 | Hide | Drawings, indicators, positions and orders, or all | | Yes | Yes; hidden drawings could still be clicked: fixed |
| 48:31 | Remove | Drawings, indicators, or both | | Yes | Yes; now one undo step |
| 49:40–50:21 | Favourites | A star on each tool; a small floating bar; the star at the bottom left shows or hides it, and is absent with no favourites | | None | G04 |

## 2. Trend line: the common ground for every tool (4:23–23:29)

| Time | Feature | How it is used | Settings, appearance | Before | Now |
|---|---|---|---|---|---|
| 4:23–4:37 | Menu before drawing | Picking a tool shows a small menu; a template can be chosen before the first click | | None | G05 |
| 4:37 | Placement | Click, move, click | | Yes | Yes |
| 4:55–5:11 | Axis highlight | The active drawing's span is a blue band on both the price and the date axis, with labels at the ends | | None | G06 |
| 4:46, 5:11–6:00 | Quick menu | Floats over the chart for the active drawing; goes when it is not active. Handles at the ends | | A docked bar plus a small click menu | G07 |
| 6:08 | Template button | Save as, apply default, saved templates | | None | G08 |
| 6:31–7:11 | Line colour | Colour grid, "+" adds a custom colour (hue and saturation) | | The browser's colour box | G09 |
| 7:11 | Width | 1 to 4 pixels; default 2 | | Yes, default 1.5 | Yes; default kept at 1.5 |
| 7:18 | Style | Solid, dashed, dotted | | Yes | Yes |
| 7:34, 15:14 | Settings | Gear, or double-click on the line | | Yes | Yes |
| 7:50 | Alert | On crossing this drawing | | Yes | Yes |
| 8:37–9:00 | Lock | A locked drawing does not move, as a whole or by its points; the chart pans instead | | Yes | Yes |
| 9:07 | More: visual order | To front, forward, backward, to back | | Yes; could fail among old drawings | G10 |
| 9:24 | Clone | A second one | | None | G11 |
| 9:33–9:49 | Copy, paste | Right-click then Paste, or ⌘V, which "is just going to paste it in the exact same spot" | | None | G11 (ours is offset) |
| 9:49–10:43 | Hide | Comes back from the object tree | | Yes | Yes |
| 10:06–11:46 | Object tree | Right-click the chart, or the icon at the bottom right. Click a row to select; lock, hide, delete on the row; Shift to pick several; folder makes a group; right-click renames it; lock, hide or delete the whole group | | A list with lock, hide, delete, up, down | G12 |
| 12:09–12:43 | Last style remembered | Each tool starts as the last one was left | | None | G13 |
| 13:56 | Delete | Backspace on the active drawing | | Yes | Yes |
| 14:35 | Clear | Right-click, Remove drawings; or the bin | | Yes | Yes |
| 15:32–15:57 | Name | Pencil beside the title; the name shows in the object tree | | None | G14 |
| 16:06–16:45 | Style tab | Colour, thickness, line style, arrow at either end | | Yes | Yes |
| 16:45–17:24 | Extend left, right; middle point; price labels that stay when not active | | | Yes | Yes |
| 17:00 | Settings window can be moved | Drag it | | Fixed | G15 |
| 17:32–18:57 | Stats | Price range, bars, date and time, distance (pixels), angle; at left, centre or right; always, or only when hovered or active | | Yes, but not on hover | G16 |
| 18:57, 20:42 | Update a template | Save again under the same name | | None | G08 |
| 19:47–20:42 | Text on the line | On, above, below; left, centre, right; colour, size, bold, italic | | Horizontal place only | G17 |
| 20:51–22:02 | Coordinates | Price and bar number of each end. The presenter calls the bar number confusing | | Price and **date and time** | Kept: it is what the presenter wished for |
| 22:02–23:22 | Visibility | Per interval kind; the object tree's eye turns yellow when a drawing is shown on some only | | One interval, or all | G18 |

## 3. Other lines, channels, pitchforks (23:29–29:59)

| Time | Tool | Placement and behaviour | Settings shown | App |
|---|---|---|---|---|
| 23:37 | Arrow | Two points, arrow on one end | As trend line | Yes |
| 24:00 | Ray | Two points, on for ever to the right | As trend line; same as "extend right" | Yes |
| 24:25 | Info line | Two points, info box | | Yes |
| 24:34 | Extended line | Both ways | | Yes |
| 24:34 | Trend angle | Shows the angle in degrees | | Yes, and the angle can be typed |
| 24:42–25:20 | Horizontal line | One click, for ever both ways | Templates | Yes |
| 25:20 | Horizontal ray | One click, for ever to the right | | Yes |
| 25:35 | Vertical line; cross line | One click | Colour | Yes |
| 25:51–26:46 | Parallel channel | Two clicks draw the line, the third the width | Fill colour and opacity from the paint bucket, may differ from the line | Yes; fill colour now in the quick menu (G07) |
| 26:46–27:35 | Regression trend | Two clicks; only their time matters | Deviations under Inputs | Yes |
| 27:35–28:21 | Flat top / bottom | Angle, then a flat side | | Yes |
| 28:29 | Disjoint channel | The second side mirrors the first | | Yes |
| 28:45–29:59 | Anchored VWAP | One click | Bands, multiplier, fill, price label | Yes |

## 4. Fibonacci and Gann (29:59–33:31)

| Time | Feature | Behaviour | App |
|---|---|---|---|
| 30:07 | Fib retracement | Two points, a colour per level | Yes |
| 30:23 | Pencil in the quick menu recolours **every** level at once | | None before; now "Colour of every level" (G09) |
| 30:39–31:11 | Levels in settings | Colour and on/off per level, fill opacity | Yes |
| 31:34 | Trend line between the points can be turned off | | Yes |
| 31:50 | Trend-based extension | Three points | Yes |
| 32:21 | Pitchfork | Three points | Yes |
| 32:43–33:23 | Gann box, square, circles, spiral | Shown, called not useful | Yes, all |

## 5. Brush and shapes (33:31–36:58)

| Time | Tool | Behaviour | App |
|---|---|---|---|
| 33:31–34:19 | Brush | Freehand; colour, thickness, templates | Drew angular lines, and a long stroke vanished: G19 |
| 34:19 | Highlighter | A brush with transparency ("15" by default, not said which way) | Yes, smooth now (G19) |
| 34:35–35:54 | Rectangle | Default purple; fill; text inside, placed left, centre or right; templates | Yes; text can now be placed top, middle or bottom (G17) |
| 35:54 | Circle, ellipse | Four points on the ellipse | Yes; ours has two |
| 36:02–36:50 | Path | Click each corner, double-click to finish, arrow at the end | Yes |
| 36:58 | Triangle, rotated rectangle | Mentioned | Yes |

## 6. Text and notes (36:58–40:16)

| Time | Tool | Behaviour | App |
|---|---|---|---|
| 36:58 | Text | Moves with the chart | Yes |
| 37:14–37:45 | Anchored text | Fixed to the window; can be dragged; size from the quick menu | None before: G20 |
| 37:45 | Anchored note | The same for a note | None before: G20 |
| 37:45 | Note, signpost | Mentioned | Yes |
| 37:45–38:25 | Tweet | Paste a link, shows the post at its date | Not applicable (decided 7 Dec 2026: private notes instead) |
| 38:34–39:44 | Idea | Paste a TradingView link; ⌘V recognises links | Not applicable; our Idea is a private note |
| 39:44–40:16 | Image | Choose a file; ⌘V also pastes an image | Choose a file: yes. Paste: no (see known differences) |

## 7. Patterns, prediction, icons (40:16–45:41)

| Time | Tool | Behaviour | App |
|---|---|---|---|
| 40:25 | XABCD and other patterns | Listed, not shown | Yes |
| 40:41–41:12 | Cyclic lines, time cycles, sine line | Click and drag the period | Yes |
| 41:20–42:49 | Long, short position | Target, stop, risk and reward; a darker part shows how far a finished trade went | Yes (theoretical, never an order) |
| 42:49 | Forecast | Move and days needed | Yes |
| 43:13–43:43 | Date range, price range, both | Info box | Yes |
| 43:50 | Projection (shown for angle) | | Sector tool |
| 43:58–44:37 | Fixed range volume profile | Two points | Yes |
| 44:37–45:41 | Icons | Colour; top and bottom handles **rotate**, side handles **scale** | Size yes, from the quick menu; no rotation or scaling by handle (see known differences) |

## 8. Layering (48:46–49:40)

Dragging a row in the object tree changes what is in front; so does More, visual order. A drawing under the pointer is
raised while hovered. App: dragging rows is new (G12); hovering shows the points but does not raise the drawing.

## 9. Shortcuts named in the video

| Shortcut | Time | App |
|---|---|---|
| Backspace deletes the active drawing | 13:56 | Yes (also Delete) |
| ⌘V pastes | 9:41 | New (⌘C, ⌘V; Ctrl on other systems) |
| Shift picks a range in the object tree | 11:06 | New |
| Double-click opens settings | 7:43 | Yes |
| Double-click ends a path | 36:18 | Yes |
