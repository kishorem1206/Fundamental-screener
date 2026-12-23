# Implementation QA

All browser tests ran on the bench: its own database (`screener_bench`), its own servers (ports 3012 and 5184), its own test users, no
outside calls. Live data was not used. Run them with `cd backend && scripts/e2e_drawings.sh [E30 …]`.

## 1. Every tool

Two cases take each of the 89 tools, one at a time, through the brief's steps.

| Step in the brief | How it was checked | Case | Result |
|---|---|---|---|
| Activate from the toolbar | Its list opened and the tool clicked; the menu before drawing names it | E45 | 89 of 89 |
| Draw | Clicks, or press and draw; the picture must change | E45 | 89 of 89 |
| Geometry | Unit snapshot of 89 geometries: the 87 old ones are identical to before; pictures looked at | Unit, E45 | 89 of 89 |
| Select, floating menu | Click on its body | E30 | 89 of 89 |
| Move | Dragged; stored points change | E30 | 89 of 89 |
| Edit a point | One point dragged | E30 | 87 of 87; the two anchored tools have one point, moving is editing |
| Settings | Every tab opened; a change made and kept | E30 | 89 of 89 |
| Change properties, see it | Colour from the quick menu: stored style and the picture change | E30, E45 | 89 of 89 stored; 87 seen. Image and icon are not judged by colour: an emoji has its own colours, and an image has none until a file is chosen |
| Undo, redo | Of the settings change | E30 | 89 of 89 |
| Save, refresh, restored | Points and style identical | E30 | 89 of 89 |
| Delete, stays deleted | Gone on the server, gone after a refresh; the picture is the empty chart again | E30, E45 | 89 of 89 |

## 2. Shared behaviour

| Case | What |
|---|---|
| E1–E16 | Place all, reload, move, undo, one handle, zoom and pan, intervals, lock, eraser, delete, hide, magnet, replay, dialog, double-click and Esc endings, Shift angles, levels, positions, regression, Gann |
| E29 | Every control of the chart page |
| E31 | 1,299 pointer moves with the brush: saved and restored |
| E32 | Last style, templates, menu before drawing; kept after a settings reset |
| E33 | Copy, paste, clone, right-click menu, order, paste on another stock |
| E34 | Object tree: drag, names, Shift, groups; one undo step each |
| E35 | Visibility on 1W, 1H, 4H, 1D |
| E36 | Ruler and zoom back |
| E37 | Favourites |
| E38 | Anchored text while panning and zooming |
| E39 | Esc, stay in drawing mode, lock all, hide all, remove all, undo |
| E40 | 45 slider edits: no refused save, one undo step |
| E41 | Crosshair settings |
| E43 | Menus stay on screen at 1600 × 1000 and 1280 × 720, light and dark; two charts |
| E44 | Several drawings moved together; clicking and dragging inside shapes |
| E46 | Kept over stock, interval, layout, and a new login on a clean browser. Another user sees nothing, and their attempts to delete or change it do nothing |

Final run on the finished code: 35 of 35 drawing and chart cases pass, with no page errors.

## 3. Speed

300 drawings of six kinds on one chart (E42), time between frames:

| Action | Median | 95th percentile |
|---|---|---|
| Pointing | 16.7 ms | 18.6 ms |
| Panning | 16.7 ms | 18.6 ms |
| Drawing with the brush | 16.7 ms | 18.6 ms |

At 60 frames a second a frame is 16.7 ms. Selecting and switching tools 25 times left no event listeners behind (861 before, 861 after).

## 4. Regression

- Browser: Research panel, Peers, valuation views, cash flow, watchlists, plan panel, ratios, score history and results odds (E17–E28) pass,
  except E23, which needs a results list cached on the bench that has expired. It does not involve drawings.
- Several of those cases, and E29, first failed because they looked for parts of the page that the redesign of 8 December had replaced. The
  tests were corrected; the pages were not changed.
- Backend: 2,243 passed, 1 skipped, 1 failed (`test_bond_returns_data`, a live outside service; failed before this work).
- Frontend: 130 unit tests pass; type check clean; the production bundle contains none of the test hooks.
- The eight drawings in the live database: kind, interval scope and style read as before (read-only check).

## 5. Checked by eye only, or not checked

- By eye: colours and spacing in both themes, axis highlight, dragging the settings dialog, a sheet of all 89 tools.
- Not checked: touch, Windows, Firefox, Safari; TradingView side by side.
