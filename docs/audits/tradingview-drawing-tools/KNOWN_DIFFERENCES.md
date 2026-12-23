# Known differences from TradingView

The comparison is with what the video says and shows. TradingView itself was not operated side by side in this work, so this
is not a claim of full parity.

## Open: could be built

| Difference | TradingView (video time) | This app |
|---|---|---|
| Icons | Handles rotate and scale (44:37) | Size from the quick menu; no rotation |
| Images | ⌘V pastes one (39:44) | Choose a file |
| Pointing at a drawing | It is raised in front (48:46) | Its points and stats show; order stays |
| Ellipse | Four points (35:54) | Two points |
| Free text | Shown on the chart as it is typed (not checked) | Typed in the settings dialog |

## On purpose

| Difference | Reason |
|---|---|
| Pasted drawings are offset by 20 pixels | TradingView pastes on the same spot, which the presenter shows is confusing (9:41) |
| No interval under 5 minutes in Visibility | The app's shortest interval |
| Coordinates use date and time, not bar numbers | Clearer; the presenter asks for it (21:46) |
| No tweets or linked ideas | Private notes instead (decision of 7 Dec 2026) |
| Dragging inside an unselected filled shape pans the chart | A large zone would otherwise block panning; click it first, then drag |
| Default width 1.5, not 2 | Existing drawings and habits; each tool remembers your own width |
| Drawings are per stock and user, private | Nothing is published |
| Positions are theoretical | The app never places orders |

## Not checked

- Exact pixel sizes, colours and wording of TradingView's menus after 0:56 of the video (see the inventory's first section).
- Touch screens, Windows and Firefox or Safari. Testing used Chromium on macOS.
- The TradingView features the presenter skips: ghost feed, table, signpost, most patterns.
