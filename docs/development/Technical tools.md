# TradingView Drawing Tools — Exhaustive Documentation Audit, Feature Specification and Phased Implementation Plan

## Objective

I want to implement a comprehensive TradingView-style drawing system in my existing Fundamental Screener application.

Primary reference:
https://in.tradingview.com/support/solutions/43000703396-drawing-tools-available-on-tradingview/

This is not a request to implement a few basic drawing tools such as Trendline, Horizontal Line and Fibonacci Retracement.

I want you to investigate **every drawing tool listed on the TradingView reference page**, navigate to the individual documentation links provided for each tool, understand their actual functionality, settings, interactions and behaviour, and prepare a comprehensive implementation plan to reproduce their functionality in our application.

The objective is to achieve the closest practical functional parity with TradingView's drawing tools.

We already have charting functionality in our application. You MUST inspect and understand the existing implementation before recommending any changes.

---

# IMPORTANT EXECUTION RULES

1. Start in Plan Mode.
2. This is initially a read-only research and architecture exercise.
3. Do not modify existing source code.
4. Do not install packages or change dependencies.
5. Do not change the database schema.
6. Do not create migrations.
7. Do not change existing APIs.
8. Do not replace the existing charting library without evaluating it first.
9. Do not assume that a feature exists just because a charting library advertises it.
10. Do not claim functional parity based on a tool merely appearing in a toolbar.
11. Inspect the actual repository and provide file paths and code references for all findings.
12. Distinguish:
    - Verified TradingView behaviour
    - Behaviour inferred from documentation
    - Behaviour that requires hands-on verification
    - Proposed implementation behaviour
13. If a TradingView documentation page is inaccessible, record it as inaccessible. Do not invent its contents.
14. Do not silently omit any drawing tool.
15. Do not begin implementation until I explicitly approve the roadmap and individual phases.

The first deliverable is a detailed research report and phased implementation plan.

---

# PHASE 0 — AUDIT THE EXISTING APPLICATION

Before researching implementation options, inspect our existing application.

Identify:

### Frontend
- Existing charting pages and components.
- Current charting library and version.
- Chart initialisation and lifecycle.
- Candle rendering implementation.
- Timeframe selector.
- Symbol selection and search.
- Indicator management.
- Existing drawing functionality, if any.
- Chart toolbar and settings.
- Existing chart overlays and indicator panels.
- State management.
- API clients and data-fetching hooks.
- Existing chart persistence mechanisms.
- Responsive layout and multi-chart support.

### Backend
- Existing chart-related API endpoints.
- OHLCV data models.
- Historical price retrieval.
- Intraday price retrieval.
- Market data providers.
- Database tables storing price data.
- Existing technical indicator calculations.
- Any existing drawing or annotation persistence.
- User preferences and settings storage.

### Existing functionality mapping

Create a table:

| Feature | Existing implementation | File path | Current capability | Gap |
|---|---|---|---|---|

Do not assume that the chart is implemented using a particular library. Inspect package files and source code.

Determine whether the current chart can support the requested drawing system or whether there are fundamental technical limitations.

---

# PHASE 1 — EXHAUSTIVE TRADINGVIEW DOCUMENTATION RESEARCH

Primary page:

https://in.tradingview.com/support/solutions/43000703396-drawing-tools-available-on-tradingview/

You MUST navigate through every individual tool documentation link listed on this page.

Do not stop after reading the category descriptions.

For every tool:

1. Open its individual documentation page.
2. Read the complete available documentation.
3. Follow relevant additional links inside that documentation.
4. Continue following links when they explain a setting, interaction, calculation, variation or related functionality.
5. Record the exact source URL.
6. Record the tool's purpose.
7. Record how the tool is placed on the chart.
8. Record how many anchor points it requires.
9. Record how the geometry is calculated.
10. Record its visual behaviour.
11. Record its editable settings.
12. Record its interaction behaviour.
13. Record its measurement or calculation outputs.
14. Record its supported variations.
15. Record any limitations or special behaviour.

Use the TradingView Help Center as the primary source. You may consult additional official TradingView documentation where necessary.

Do not substitute generic trading knowledge for documented TradingView behaviour.

## Mandatory tool inventory

Use the following inventory as the initial checklist. Verify it against the live reference page and add any missing tools.

### A. Cursors
- Cross
- Dot
- Arrow
- Demonstration
- Magic
- Eraser

### B. Trend tools
- Trendline
- Ray
- Info line
- Extended line
- Trend angle
- Horizontal line
- Horizontal ray
- Vertical line
- Crossline
- Parallel channel
- Regression trend
- Flat top/bottom
- Disjoint channel
- Pitchfork
- Inside pitchfork
- Schiff pitchfork
- Modified Schiff pitchfork

### C. Fibonacci and Gann tools
- Fibonacci retracement
- Trend-based Fib extension
- Fib channel
- Fib time zone
- Fib speed resistance fan
- Trend-based Fib time
- Fib circles
- Fib spiral
- Fib speed resistance arcs
- Fib wedge
- Pitchfan
- Gann box
- Gann square fixed
- Gann square
- Gann fan

### D. Pattern tools
- XABCD pattern
- Cypher pattern
- Head and shoulders
- ABCD pattern
- Triangle pattern
- Three drives pattern
- Elliott waves patterns
- Cyclic lines
- Time cycles
- Sine line

For Elliott Waves, investigate the available wave drawing variations individually rather than treating them as one generic drawing.

### E. Forecasting and measurement
- Long position
- Short position
- Position forecast
- Bars pattern
- Ghost feed
- Sector
- Anchored VWAP
- Fixed range volume profile
- Anchored volume profile
- Price range
- Date range
- Date and price range
- Measure

### F. Geometric shapes
- Rectangle
- Rotated rectangle
- Path
- Circle
- Ellipse
- Polyline
- Triangle
- Arc
- Curve
- Double curve
- Brush
- Highlighter
- Arrow
- Arrow marker
- Arrow marks

### G. Annotation tools
- Text
- Note
- Price note
- Pin
- Table
- Callout
- Comment
- Price label
- Signpost
- Image
- X posts and ideas
- Icons

### H. Chart management utilities
- Zoom in
- Strong magnet
- Weak magnet
- Snap to indicators
- Keep drawing
- Lock drawings
- Hide drawings
- Hide indicators
- Hide positions and orders
- Hide all
- Sync drawings across layouts
- Remove drawings
- Remove indicators
- Remove drawings and indicators

Some tools may not have a separate documentation link. Record this explicitly and research the available official documentation or interface behaviour without inventing details.

## Required research output

Create:

`TRADINGVIEW_DRAWING_TOOLS_DOCUMENTATION_CATALOG.md`

Organise it by category.

For every tool, include:

| Field | Description |
|---|---|
| Tool name | Exact TradingView name |
| Category | Drawing category |
| Documentation URL | Individual source URL |
| Purpose | What the tool does |
| Anchor points | Required placement points |
| Geometry | How the drawing is constructed |
| Appearance | Lines, fills, labels, handles, etc. |
| Settings | All documented configurable settings |
| Interactions | Drag, resize, rotate, edit, delete, etc. |
| Measurements | Calculations or values displayed |
| Variations | Different versions or modes |
| Dependencies | Required chart capabilities |
| Implementation complexity | Low / Medium / High / Very High |
| Verification status | Verified / Partially verified / Inaccessible |

Include screenshots or visual references only where legitimately accessible and useful. Do not copy protected TradingView assets into our application.

**Completion requirement:** Every item in the inventory must have a documented status. No silent omissions.

---

# PHASE 2 — INTERACTION AND BEHAVIOUR SPECIFICATION

A drawing tool is not complete simply because a line or shape can be displayed.

Study the interactions and document the expected behaviour.

Investigate:

### Drawing placement
- Single-click placement.
- Two-point placement.
- Multi-point placement.
- Click-and-drag placement.
- Preview while moving the cursor.
- Confirmation and cancellation.
- Escape-key behaviour.
- Right-click behaviour.
- Double-click completion, where applicable.

### Editing
- Select an existing drawing.
- Show selection handles.
- Move the entire drawing.
- Move individual anchor points.
- Resize.
- Rotate.
- Change geometry.
- Edit text and labels.
- Duplicate.
- Delete.
- Lock and unlock.

### Settings
Investigate the settings available for each applicable drawing:

- Line colour.
- Line thickness.
- Line style.
- Background and fill colour.
- Opacity.
- Border.
- Labels.
- Text formatting.
- Price levels.
- Level percentages.
- Level visibility.
- Extend left/right.
- Coordinate values.
- Visibility by timeframe.
- Visibility by interval.
- Visibility by date range.
- Display precision.
- Font size.
- Measurement labels.

Do not assume all tools share identical settings. Build a tool-specific settings matrix.

### Global drawing controls
Investigate:

- Undo and redo.
- Magnet modes.
- Snap to OHLC.
- Snap to indicators.
- Keep drawing mode.
- Lock all drawings.
- Hide/show drawings.
- Remove selected drawing.
- Remove all drawings.
- Drawing templates.
- Copy/paste.
- Duplicate.
- Object tree or drawing list.
- Drawing synchronization across chart layouts.

### Persistence
Determine how we should persist:
- Drawings.
- Anchor coordinates.
- Drawing settings.
- Drawing templates.
- Visibility settings.
- Locked state.
- Drawing order.
- Chart layout association.
- Symbol association.
- Timeframe association.

Recommend a robust data model that can support all drawing categories without creating a separate database table for every tool.

---

# PHASE 3 — TECHNICAL IMPLEMENTATION AND LIBRARY EVALUATION

Evaluate whether our existing charting library can support these requirements.

Investigate:

1. Existing charting library.
2. TradingView Lightweight Charts.
3. TradingView Advanced Charts.
4. Apache ECharts.
5. Highcharts Stock.
6. Other genuinely relevant libraries, if necessary.

For each, assess:

- Candlestick rendering.
- Custom overlays.
- Coordinate conversion.
- Price/time coordinate systems.
- Multi-point drawing geometry.
- Interactive handles.
- Mouse and keyboard events.
- Separate indicator panes.
- Volume profile support.
- Custom rendering.
- Canvas/SVG performance.
- Multi-chart layouts.
- Persistence.
- Mobile interaction.
- Licensing and usage restrictions.
- Commercial-use limitations.
- Ability to use with our existing data sources.

IMPORTANT:

Do not assume that TradingView Advanced Charts or Lightweight Charts provides the complete Supercharts drawing-tool collection.

Verify the actual API and available primitives.

Also investigate whether the existing chart library can be extended with a custom drawing engine.

Provide a comparison matrix and a recommendation based on our actual application.

Do not recommend replacing the current library merely because another library has more features.

---

# PHASE 4 — DRAWING ENGINE ARCHITECTURE

Design a reusable drawing engine.

The architecture should support all drawing tools through a common framework.

Investigate the following components:

### Drawing registry
Each tool should have:
- Unique identifier.
- Display name.
- Category.
- Icon reference.
- Required anchor count or placement strategy.
- Default settings.
- Geometry implementation.
- Rendering implementation.
- Interaction implementation.
- Serialization/deserialization.
- Validation.

### Drawing lifecycle
Define:
- Idle.
- Tool selected.
- Placement in progress.
- Preview.
- Drawing completed.
- Selected.
- Editing.
- Locked.
- Hidden.
- Deleted.

### Coordinate system
This is critical.

Drawings must remain correctly attached to the intended market data when:
- Zooming in/out.
- Scrolling horizontally.
- Changing timeframe.
- Changing chart dimensions.
- Resizing the browser.
- Switching symbols.
- Changing candle intervals.
- Loading additional historical candles.

Investigate the correct coordinate representation.

Do not store drawings only as raw screen pixels.

Prefer stable chart-domain coordinates such as:
- Time or timestamp.
- Price.
- Bar index only where justified.
- Indicator-pane value where relevant.

Explain how drawings should behave when a symbol or timeframe changes.

### Geometry engine
Design reusable geometry functions for:
- Lines.
- Rays.
- Extended lines.
- Parallel lines.
- Channels.
- Rectangles.
- Rotated rectangles.
- Circles and ellipses.
- Arcs.
- Curves.
- Polygons.
- Fibonacci levels.
- Gann constructions.
- Pattern structures.
- Measurement regions.

### Rendering
Evaluate:
- Canvas rendering.
- SVG rendering.
- Existing chart library primitives.
- Hybrid approaches.

Consider performance with many drawings and indicators.

### Event system
Define mouse, pointer, keyboard, touch and selection handling.

### Undo/redo
Design an operation-based undo/redo mechanism.

### Persistence
Design a versioned JSON representation for drawings.

Include schema validation and migration strategy for future drawing-engine versions.

---

# PHASE 5 — TOOL-BY-TOOL IMPLEMENTATION SPECIFICATION

Create a detailed implementation specification for every tool in the documentation catalog.

For each tool, define:

1. Exact user-facing behaviour.
2. Placement workflow.
3. Anchor-point model.
4. Geometry calculation.
5. Rendering behaviour.
6. Editing behaviour.
7. Settings panel.
8. Measurement outputs.
9. Persistence representation.
10. Unit tests.
11. Acceptance criteria.

For example, a Trendline should not merely connect two points.

Its specification must address:
- Two anchor points.
- Price/time coordinate mapping.
- Line extension behaviour.
- Trendline selection.
- Moving the line.
- Editing either endpoint.
- Colour and width.
- Visibility.
- Persistence.
- Timeframe changes.
- Zoom and pan.
- Magnet snapping.

Apply equivalent depth to every other tool, according to its actual documented behaviour.

For Fibonacci Retracement, investigate:
- Anchor placement.
- Direction.
- Default levels.
- Custom levels.
- Level labels.
- Level visibility.
- Level colours.
- Extension behaviour.
- Reversal or inversion behaviour, if documented.
- Price and percentage labels.

For Long/Short Position tools, investigate:
- Entry.
- Stop loss.
- Target.
- Risk/reward ratio.
- Potential profit and loss.
- Quantity assumptions.
- Displayed percentages.
- Editable risk/reward regions.

Do not use these examples as a substitute for researching the remaining tools.

---

# PHASE 6 — INTEGRATION WITH OUR EXISTING SCREENER

The drawing system must integrate with the existing application rather than become a disconnected chart demo.

Investigate:

### Stock coverage
- All stocks in our existing database.
- NSE symbols and exchange mapping.
- Symbol search.
- Stock switching.
- Watchlists.
- Sector and industry context.

### Timeframes
Evaluate support for:
- 1 minute.
- 5 minutes.
- 10 minutes.
- 15 minutes.
- 30 minutes.
- 1 hour.
- 2 hours.
- 4 hours.
- Daily.
- Weekly.
- Monthly.

Determine which intervals can be sourced reliably from our existing data provider.

### Multi-timeframe drawings
Investigate:
- Drawings visible across multiple timeframes.
- Drawings tied to a specific timeframe.
- Higher-timeframe support/resistance levels on lower-timeframe charts.
- Drawing synchronization across multiple charts.
- Whether drawings should use timestamps or bar indices.

### Existing indicators
Drawings must work with price and indicator panes.

Examples:
- Trendline on price.
- Trendline on RSI.
- Horizontal level on MACD.
- Drawing against Bollinger Bands.
- Drawing against volume.
- Snap to indicator values.

### Existing technical screeners
Evaluate possible future integration with:
- Stage Analysis.
- Trendline breakout screener.
- Bollinger Bands.
- RSI divergence.
- MACD.
- Relative strength.
- Support and resistance.
- Sector strength.

Do not modify these screeners as part of the initial drawing-engine implementation.

---

# PHASE 7 — PERFORMANCE AND RELIABILITY

Our application covers approximately 750 stocks.

Evaluate:
- Number of drawings per chart.
- Number of simultaneously open charts.
- Rendering performance.
- Memory consumption.
- Event-handling efficiency.
- Data loading.
- Drawing persistence.
- Large historical datasets.
- Browser resizing.
- Mobile/tablet interactions.

Do not load all 750 stocks' chart histories simultaneously.

Recommend lazy loading, caching and efficient rendering.

Define measurable performance acceptance criteria based on the existing application and realistic hardware.

---

# PHASE 8 — FINAL ROADMAP

Create a phased implementation roadmap.

Do not implement anything yet.

I expect the following broad structure, but modify it if the technical audit suggests a better sequence.

| Phase | Scope |
|---|---|
| 0 | Existing chart audit and baseline |
| 1 | Complete TradingView documentation catalog |
| 2 | Library and technical feasibility evaluation |
| 3 | Drawing-engine architecture and data model |
| 4 | Core drawing engine and interaction framework |
| 5 | Basic trend and horizontal tools |
| 6 | Channels and advanced trend tools |
| 7 | Fibonacci and Gann tools |
| 8 | Geometric shapes and annotation tools |
| 9 | Measurement and position tools |
| 10 | Pattern and Elliott Wave tools |
| 11 | Volume-based drawing tools |
| 12 | Chart management utilities |
| 13 | Persistence, templates and multi-chart synchronization |
| 14 | Multi-timeframe and indicator-pane integration |
| 15 | Performance, testing and visual/functional parity review |

You may split phases into smaller independently testable subphases.

For every phase specify:

- Scope.
- Exact tools/features.
- Existing files affected.
- New files proposed.
- Dependencies.
- Database changes, if any.
- API changes, if any.
- Testing requirements.
- Acceptance criteria.
- Risks.
- Rollback strategy.
- Estimated complexity.
- Prerequisites.

Each phase must be independently reviewable and approved.

Do not combine unrelated tools into a large implementation phase simply to reduce the phase count.

---

# REQUIRED DELIVERABLES

Create the following Markdown documents only:

1. `TRADINGVIEW_DRAWING_TOOLS_DOCUMENTATION_CATALOG.md`
   - Exhaustive list of tools and their individual documentation findings.

2. `TRADINGVIEW_DRAWING_INTERACTION_SPECIFICATION.md`
   - Detailed tool interactions, settings, placement, editing and behaviour.

3. `TRADINGVIEW_DRAWING_CURRENT_STATE_AUDIT.md`
   - Existing chart implementation and capability gaps.

4. `TRADINGVIEW_DRAWING_LIBRARY_EVALUATION.md`
   - Library comparison, licensing and feasibility.

5. `TRADINGVIEW_DRAWING_ENGINE_ARCHITECTURE.md`
   - Proposed drawing-engine architecture, coordinate system, geometry, event handling and persistence.

6. `TRADINGVIEW_DRAWING_FEATURE_GAP_ANALYSIS.md`
   - TradingView capability versus existing application versus proposed implementation.

7. `TRADINGVIEW_DRAWING_IMPLEMENTATION_ROADMAP.md`
   - Phased plan with file-level scope, dependencies, tests, acceptance criteria and rollback.

8. `TRADINGVIEW_DRAWING_OPEN_DECISIONS.md`
   - Questions requiring my decision, unresolved technical limitations and inaccessible documentation.

Use diagrams where useful.

Include source URLs throughout the documentation.

---

# QUALITY CONTROL

Before presenting the final plan:

- Reconcile the tool inventory against the original TradingView page.
- Confirm that every listed tool has an entry in the catalog.
- Confirm that every available individual documentation link was visited.
- Identify links that lead to the same documentation page.
- Identify tools without dedicated documentation.
- Identify additional relevant documentation discovered through nested links.
- Ensure that no category or tool was silently omitted.
- Ensure that proposed functionality is based on evidence rather than assumptions.
- Ensure that the implementation plan accounts for the existing chart rather than replacing it unnecessarily.

Create a final coverage matrix:

| Category | Tools listed | Tools researched | Fully documented | Partially documented | Inaccessible |
|---|---:|---:|---:|---:|---:|

The totals must reconcile.

## COPYRIGHT AND IMPLEMENTATION BOUNDARY

We want equivalent functionality and comparable user workflows, not TradingView's proprietary source code.

Implement original code and original UI components. Do not copy TradingView's proprietary source, logos, branding, illustrations, icons or protected assets. Use independently created icons and styling while reproducing the documented functional behaviour.

Do not imply that our application is affiliated with TradingView.

## STOP CONDITION

After completing the research and creating the eight documents:

1. Summarise the existing chart capabilities.
2. Summarise the number of drawing tools researched.
3. Identify the most important technical limitations.
4. Recommend the charting/drawing architecture.
5. Present the implementation phases in dependency order.
6. List decisions requiring my approval.

**STOP. Do not implement any drawing tools until I review the research and explicitly approve the first implementation phase.**