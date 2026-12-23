# Feature gap matrix

Statuses: **Correct** (already implemented correctly) · **Refine** (implemented, needs refinement) · **Partial** · **Missing** ·
**N/A** · **Investigate**. "Status before" is the finding of the audit; "Result" is where it stands now.
Paths are under `frontend/src/pages/technical/chart/` unless they start with `backend/`. Browser cases (E-numbers) are in
`backend/scripts/e2e_drawings.py` and `e2e_drawing_workflow.py`; unit tests in `frontend/tests/drawings/`.

| ID | Feature (video time) | Reference behaviour | Before | Status before | Change and files | Accepted when | Tests | Result |
|---|---|---|---|---|---|---|---|---|
| G01 | Crosshair look (1:12) | Colour, opacity, thickness, style | Free, snap or hidden only | Partial | `shell/Dialogs.tsx`, `engine/ChartView.tsx`, `chartApi.ts` | Kept after a reload; reset returns the default | E41 | Done |
| G02 | Measure (45:41) | Two clicks; next click clears; nothing kept | Left a saved drawing | Refine | Ruler in `drawings/useDrawings.ts`, `DrawingsPrimitive.ts`; also Shift and click. The saved Date and price range tool stays | No drawing saved | E36 | Done |
| G03 | Zoom out (45:58) | Returns to the exact earlier view | Widened by a fixed amount | Refine | `useDrawings.ts` (`zoomBack`), `layout/ChartCell.tsx` | Same range to within half a bar | E36 | Done |
| G04 | Favourites (49:40) | Stars, floating bar, show/hide star | None | Missing | `shell/FavoritesBar.tsx`, `shell/LeftRail.tsx`, saved per user | Starred, moved, used, hidden, kept | E37 | Done |
| G05 | Menu before drawing (4:23) | Template choice before the first click | None | Missing | `drawings/QuickBar.tsx` | Look applies to the next drawing | E32, E45 | Done |
| G06 | Axis highlight (4:55) | Blue bands and labels on both axes | None | Missing | `drawings/DrawingsPrimitive.ts` | Shown for the selected drawing only | Unit; screenshots | Done |
| G07 | Quick menu (5:11) | Floating, for the active drawing | Docked bar and a second small menu | Refine | `drawings/QuickBar.tsx` replaces `DrawingBar.tsx` | On screen at 1280 × 720, both themes | E30, E43 | Done |
| G08 | Templates (6:08, 11:54) | Save, apply, overwrite, default, in menu and dialog | None | Missing | `drawings/Templates.tsx`, `workflow.ts`; `backend/app/technical/chart/store.py` | Survive reload and a settings reset | E32, unit, backend | Done |
| G09 | Colours (6:31, 30:23) | Grid, custom colours, opacity; one colour for all Fib levels | Browser colour box | Refine | `drawings/ColorPicker.tsx`, `palette.ts` | Every tool can be recoloured | E30, E45 | Done |
| G10 | Visual order (9:07, 48:46) | Front, forward, backward, back | Worked by swapping stored numbers; equal ones did not move | Refine | `workflow.ts` (`restack`) | Right after any sequence of moves | Unit (300 moves), E33 | Done |
| G11 | Clone, copy, paste (9:24) | Clone; ⌘C; ⌘V or right-click, Paste | None | Missing | `workflow.ts`, `useDrawings.ts`, `drawings/DrawingMenu.tsx`, `layout/ChartMenu.tsx` | Also onto another stock | E33, unit | Done, pasted with an offset |
| G12 | Object tree (10:06) | Groups, Shift, rename, drag, row actions | Plain list | Partial | `drawings/ObjectTree.tsx` rewritten | Group actions are one undo step | E34 | Done |
| G13 | Last style remembered (12:09) | Per tool | None | Missing | `workflow.ts`, `useDrawings.ts` | Survives a reload; other tools untouched | E32 | Done |
| G14 | Names (15:32) | Pencil in the dialog; shown in the tree | None | Missing | `drawings/DrawingSettings.tsx`, `ObjectTree.tsx` | Both ways | E30, E34 | Done |
| G15 | Movable dialog (17:00) | Dragged by its title | Fixed | Refine | `DrawingSettings.tsx` | Moves | Manual | Done |
| G16 | Stats on hover (18:15) | Shown when pointed at or active | Only when selected | Refine | `DrawingsPrimitive.ts` | Appear and go | Unit | Done |
| G17 | Text place (19:47, 35:07) | On, above, below; left, centre, right | Horizontal only | Partial | `drawings/settings.ts`, `DrawingSettings.tsx` | Drawn where chosen | Settings unit tests | Done |
| G18 | Visibility by interval (22:02) | Ranges per interval kind; yellow eye | One interval or all | Partial | `workflow.ts`, `interaction.ts`, `DrawingSettings.tsx`. Shortest interval is 5 minutes | Right on 1H, 4H, 1D, 1W | E35, unit | Done |
| G19 | Brush, highlighter (33:31) | Smooth freehand | Angular; **a stroke over 500 points was refused by the server and vanished** | Refine (bug) | `drawings/stroke.ts`, `geometry.ts` (`fromXFine`): points lie where the pointer was, not on candles | 1,299 pointer moves saved and restored | E31, unit | Done |
| G20 | Anchored text and note (37:14) | Fixed to the window, can be dragged | None | Missing | `drawings/tools.ts`, `workflow.ts`, `backend/.../store.py` | Do not move on pan or zoom | E38 | Done |
| G21 | Several drawings at once (11:06) | Restyle, lock, hide, delete, move together | None | Missing | `useDrawings.ts` | One undo step | E34, E44 | Done |
| G22 | Toolbar arrangement (3:44) | One button per group, arrow opens the list, last tool on the button | 12 buttons, other tools behind right-click | Refine | `shell/LeftRail.tsx`, `drawings/glyphs.tsx` | Every tool reachable from the lists | E29, E45 | Done |
| G23 | Selecting filled shapes | Not stated in the video | Rectangle, triangle, ellipse only by their edge | Refine | `tools.ts` (`insideTool`), `interaction.ts` | Click inside selects; drag inside an unselected one pans | E33, E44 | Done |
| G24 | Overlapping drawings (48:46) | The front one is active | The **back** one was picked when neither had been reordered | Refine (bug) | `interaction.ts` (`pickAt`) | The one painted on top | E33 | Done |
| G25 | Hidden drawings (48:16) | Gone | Could still be clicked | Refine (bug) | `useDrawings.ts` | Click does nothing | E39 | Done |
| G26 | Many quick edits | Not stated | Second save could be refused as "changed in another tab" | Refine (bug) | `drawings/saveQueue.ts` | 45 slider edits, none refused, one undo step | E40, unit | Done |
| G27 | Icons (44:37) | Rotate and scale by handles | Size from the menu | Partial | None | | | **Open** |
| G28 | Paste an image (39:44) | ⌘V | Choose a file | Partial | None | | | **Open** |
| G29 | Hovered drawing raised (48:46) | Drawn in front while pointed at | Not raised | Refine | None | | | **Open** |
| G30 | Tweets, TradingView ideas (37:45) | Link shown at its date | Private notes | N/A | Decided 7 Dec 2026 | | | N/A |
| G31 | Bar numbers in coordinates (20:51) | Bar number | Date and time | N/A | Date and time is what the presenter wanted | | | Kept |
| G32 | Lines, channels, pitchforks, Fibonacci, Gann, patterns, cycles, positions, volume profiles, magnet, stay in drawing mode, lock all, hide, remove, eraser, alerts, coordinates, stats, arrow ends, extend, middle point, price labels | As in the inventory | Present | Correct | Shared improvements only | Still work | E1–E16, E30, E45 | Kept |
