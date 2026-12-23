# Implementation changelog

23 December 2026. Nothing is committed. Paths are under `frontend/src/pages/technical/chart/` unless they start with
`frontend/` or `backend/`.

## New for the user

- **Toolbar** in TradingView's order: one button per group showing the tool used last, a small arrow for the list, a star on
  every tool. A right-click or long press still opens the list.
- **Favourites bar**: starred tools on a small bar that can be dragged, hidden and shown.
- **Quick menu** over the chart for the selected drawing, and before drawing for the tool just picked. It can be dragged. While a
  drawing is half made it fades and lets clicks through.
- **Templates** and **last style remembered**, per tool, kept on the server.
- **Colour grid** with custom colours and opacity.
- **Clone, copy, paste**, also onto another stock. **Right-click menu** on a drawing.
- **Several drawings at once**: ⌘ / Ctrl on the chart, Shift or ⌘ / Ctrl in the object tree. Move, restyle, lock, hide and delete
  together, as one undo step.
- **Object tree**: names, groups, drag to reorder, a gold eye for drawings shown on some intervals only.
- **Axis highlight** and labels for the selected drawing.
- **Visibility** by ranges of minutes (from 5), hours, days, weeks, months.
- **Settings dialog**: rename, templates, dragged by its title, text above, on or below.
- **Ruler** that leaves nothing behind, also by Shift and click. **Zoom out** goes back to exactly the earlier view.
- **Anchored text** and **anchored note**.
- **Crosshair** colour, opacity, width and style.
- Filled shapes can be selected by clicking inside them.

## Faults found and fixed

| Fault | Cause | Fix |
|---|---|---|
| A long brush stroke vanished | Over 500 points the server refuses it | Thinned on screen to at most 400, keeping its shape |
| Brush lines were angular, and stepped on steep parts | Straight pieces; each point was moved onto a candle | One curve through points that lie where the pointer was |
| "Changed in another tab" after two quick edits | The second save carried the old version | Saves of a drawing queue, and only the newest waits |
| A click took the drawing behind | Equal order was searched from the bottom up | Searched as painted, from the top |
| Hidden drawings could be clicked | Hiding only stopped the painting | Only what is on screen can be picked |
| Bring forward did nothing for some drawings | Swapped equal numbers | New order worked out from the stack |
| "Reset to defaults" in chart settings dropped the user's own ratios | The whole row was replaced | Ratios and drawing preferences are kept |

## Files

**New:** `drawings/` `workflow.ts`, `saveQueue.ts`, `stroke.ts`, `palette.ts`, `QuickBar.tsx`, `DrawingMenu.tsx`, `Popover.tsx`,
`ColorPicker.tsx`, `Templates.tsx`, `glyphs.tsx`; `shell/FavoritesBar.tsx`; `frontend/tests/drawings/workflow.test.ts`;
`backend/scripts/e2e_drawing_workflow.py`.

**Removed:** `drawings/DrawingBar.tsx`. Everything it did is in the quick menu or the dialog.

**Changed:** `drawings/` `useDrawings.ts`, `DrawingsPrimitive.ts`, `ObjectTree.tsx`, `DrawingSettings.tsx`, `interaction.ts`,
`geometry.ts`, `settings.ts`, `tools.ts`; `shell/LeftRail.tsx`, `shell/Dialogs.tsx`; `layout/ChartCell.tsx`,
`layout/ChartMenu.tsx`; `engine/ChartView.tsx`; `ChartTab.tsx`; `chartApi.ts`; `frontend/src/daylight/daylight.css`;
`backend/app/technical/chart/store.py`; `backend/app/routes/technical/chart.py` (one new route); the tests
`registry.test.ts`, its geometry snapshot (two tools added, none changed) and `backend/tests/technical/test_chart_w1.py`;
`backend/scripts/e2e_drawings.py`; and the rebuilt `backend/app/reporting/templates/export_dashboard_template.html`.

## Storage

No migration. In the existing row of chart settings (`chart_user_settings.settings`) a section `drawing` holds templates, last styles and
favourites, at most 100 KB, saved by `PUT /api/technical/chart/drawing-prefs`. In a drawing's `style` these keys are new and
optional: `name`, `groupId`, `groupName`, `vis`, `textValign`. A drawing without them behaves as before. The positions of the menu
and the favourites bar, custom colours and the clipboard stay in the browser.

## Undoing it

Restore the changed files and delete the new ones. Saved drawings stay valid: older code ignores the new keys. Drawings of the two
new tools would not be shown by older code.
