# Implementation plan

Written from the gap matrix, in the order the work was done. The chart engine, tool registry, undo history and storage are
kept; no library is added.

| Step | Work | Gaps | Depends on | Risk and how it is contained |
|---|---|---|---|---|
| 1 | Pure helpers with unit tests: looks and templates, copies, order, visibility rules, stroke thinning | G08, G10, G11, G13, G18, G19 | | Old drawings lack the new keys. A missing key always means the old behaviour |
| 2 | Storage: a "drawing" section in the chart settings row, its own endpoint; two new tool names | G04, G08, G13, G20 | 1 | Saving or resetting chart settings must not lose templates: tested. No migration |
| 3 | Renderer: axis bands, hover, ruler, smooth strokes, text place | G02, G06, G16, G17, G19 | 1 | Geometry snapshot of all 87 existing tools must not change |
| 4 | Interaction: multi-select, copy and paste, exact zoom back, save queue, picking rules | G03, G11, G21, G23–G26 | 1, 3 | Existing browser cases for drawing, moving, undo |
| 5 | Interface: toolbar, favourites, quick menu, colour grid, templates, right-click menu, object tree, dialog, crosshair settings | G01, G04, G05, G07–G09, G12, G14, G15, G22 | 1–4 | Old bar removed only when all it did is in the new menu |
| 6 | QA on the bench: every tool, shared behaviour, speed, regression | All | 1–5 | Production data is never touched |

Left out on purpose: icon rotation and scale handles (G27), pasting images (G28), raising a hovered drawing (G29), tweets and
linked ideas (G30). One-minute intervals are not offered, as the brief asks.
