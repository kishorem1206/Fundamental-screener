// Explanation of the Stage Screener. The rules and defaults here mirror
// backend/app/technical/stages/classify.py and settings.py; update them together.
import GuideBook, { Bands, Box, GOLD, Heading, INK, RULE, SOFT, TITLE_FONT, type GuidePage } from "../../shared/components/GuideBook";

const STAGES: { stage: number; name: string; swatch: string; asks: string; why: string; tests: [string, string][]; note: string }[] = [
  { stage: 1, name: "Basing", swatch: "#3b78c9", asks: "Has a falling stock stopped falling and started moving sideways?",
    why: "Sellers are running out and buyers are quietly taking shares. Nothing is proven yet: a base can break upwards or downwards.",
    tests: [["30-week average is flat (within 1% over 4 weeks)", "25"], ["It follows a decline", "20"], ["12-week range is 30% or less", "20"], ["No new low for 8 weeks", "15"], ["Weekly swings have narrowed", "10"], ["Close within 10% of the average", "10"]],
    note: "Stage 1 can only follow Stage 4 or an earlier Stage 1." },
  { stage: 2, name: "Advancing", swatch: "#17805c", asks: "Is the price above a rising 30-week average, with buyers in control?",
    why: "This is the only stage Weinstein buys. Most of a stock's rise tends to happen here.",
    tests: [["Close above the 30-week average", "20"], ["30-week average rising (over 1% in 4 weeks)", "20"], ["Higher highs and higher lows", "15"], ["10-week average above the 30-week", "10"], ["Stronger than the Nifty 500", "10"], ["Relative strength improving", "10"], ["Up weeks carry more volume (1.1x or more)", "10"], ["Weekly MACD above its signal", "5"]],
    note: "A running Stage 2 may dip up to 3% under the average, because pullbacks are normal." },
  { stage: 3, name: "Topping", swatch: "#c9941f", asks: "Has a rising stock stopped rising?",
    why: "Large holders may be selling into strength. The chart can look like Stage 1, which is why what came before matters.",
    tests: [["30-week average has flattened", "20"], ["It follows an advance", "20"], ["Holding a range within 20% of the high", "15"], ["Relative strength weakening", "15"], ["A recent new high failed", "10"], ["Down weeks carry more volume (0.9x or less)", "10"], ["Close within 10% of the average", "10"]],
    note: "Stage 3 can only follow Stage 2 or an earlier Stage 3. Weinstein takes profits here." },
  { stage: 4, name: "Declining", swatch: "#a8342c", asks: "Is the price below a falling 30-week average, with sellers in control?",
    why: "Weinstein's rule is to avoid these however cheap they look. A low price is not a floor.",
    tests: [["Close below the 30-week average", "20"], ["30-week average falling (over 1% in 4 weeks)", "20"], ["Lower highs and lower lows", "15"], ["10-week average below the 30-week", "10"], ["Weaker than the Nifty 500", "10"], ["Relative strength falling", "10"], ["Down weeks carry more volume", "10"], ["Weekly MACD below its signal", "5"]],
    note: "A base that clearly fails also counts as Stage 4, before the average has turned." },
];

const COLUMNS: [string, string][] = [
  ["Confidence", "How well the evidence fits the stage, not how likely the stock is to rise."],
  ["SMA slope, From SMA", "How much the 30-week average moved in 4 weeks, and how far the close is from it."],
  ["RS", "The stock divided by the Nifty 500, as a % above or below its own 52-week average. Above 0 means it is ahead of its usual pace. The arrow shows the last 4 weeks."],
  ["Volume", "This week's daily volume against the 10 weeks before, so a holiday week stays fair."],
  ["Stage change", "The previous stage and weeks in this one. \"Watch\" marks a likely next stage; \"pending\" means a change is waiting for its second week."],
];

const LISTS: [string, string][] = [
  ["Stage 2 Opportunities", "Stage 2, above a rising average, relative strength improving, up weeks on 1.1x the volume, not Weakening. Within 10% of the high or a breakout in 8 weeks comes first."],
  ["New Stage 2", "Entered Stage 2 in the last 4 weeks."],
  ["Stage 2, RS improving", "Relative strength rose over the last 4 weeks."],
  ["Transition watch", "Meeting 4 of the 5 checks for the next stage. A prompt to look, not a stage change."],
];

const STEPS = [
  "Start with the distribution. When few stocks are in Stage 2, the market itself is weak.",
  "Open Stage 2 Opportunities. Stocks near a high come first, and in our test that was the strongest thing to look for.",
  "Open a stock and read the chart, then the conditions for and against. Check that the story fits the picture.",
  "Run a full analysis on the ones that matter, or see them on the Combined Score page. A stage knows nothing about the business.",
  "Use Transition watch for what you already hold. A Stage 2 stock moving towards Stage 3 is a reason to look again.",
];

function pages(go: (page: number) => void): GuidePage[] {
  const row = (name: string, page: number, swatch?: string, first?: boolean) => (
    <button key={name} onClick={() => go(page)} className="w-full text-left" style={{ display: "flex", alignItems: "center", gap: 10, padding: "6px 12px", borderTop: first ? undefined : `1px solid ${RULE}`, color: INK }}>
      <span style={{ width: 10, height: 10, borderRadius: 2, background: swatch ?? "transparent", flexShrink: 0 }} /><span style={{ flex: 1 }}>{name}</span><span style={{ color: SOFT }}>{page + 1}</span>
    </button>
  );
  return [
    { label: "Introduction", node: <>
      <Heading eyebrow="Stage analysis" title="Understanding the Stage Screener" />
      <p style={{ marginBottom: 10 }}>Stan Weinstein's idea is that a stock moves through four stages: it bases, advances, tops and declines, and then the cycle starts again. He read the stage from a weekly chart, using the 30-week moving average.</p>
      <Box title="How it is read here">Every stock is read from its weekly prices, using several conditions at once. No single indicator decides a stage, and no model is involved: only rules you can see.</Box>
      <Box title="The four stages">
        {STAGES.map((s) => <div key={s.stage} style={{ display: "flex", alignItems: "center", gap: 8 }}><span style={{ width: 10, height: 10, borderRadius: 2, background: s.swatch }} /><b>Stage {s.stage}</b> {s.name}</div>)}
      </Box>
      <Box>A separate read. It uses prices only and takes nothing from your other scores. The Combined Score page reads its result; nothing flows back.</Box>
    </> },
    { label: "Contents", node: <>
      <Heading eyebrow="Contents" title="In this book" />
      <div style={{ border: `1px solid ${RULE}`, borderRadius: 8, overflow: "hidden" }}>
        {STAGES.map((s, i) => row(`Stage ${s.stage}: ${s.name}`, 2 + i, s.swatch, i === 0))}
        {row("How a stage is decided", 6)}
        {row("Inside Stage 2", 7)}
        {row("The columns", 8)}
        {row("The ready-made lists", 9)}
        {row("How to use it", 10)}
        {row("What it does not do", 11)}
      </div>
      <p style={{ marginTop: 10, fontSize: 12.5, color: SOFT }}>Numbers in this book are the defaults. You can change them under Thresholds on the page.</p>
    </> },
    ...STAGES.map((s) => ({ label: `Stage ${s.stage}`, node: <>
      <Heading eyebrow={`Stage ${s.stage}`} title={s.name} />
      <Box title="The question">{s.asks}</Box>
      <Box title="Why it matters">{s.why}</Box>
      <Bands rows={s.tests} value="Points" />
      <p style={{ marginTop: 10, fontSize: 12.5, color: SOFT }}>{s.note}</p>
    </> })),
    { label: "How a stage is decided", node: <>
      <Heading eyebrow="The rules" title="How a stage is decided" />
      <Box title="1. Is the stage possible?">The 30-week average's direction, the price's side of it and what came before must all allow it. Each week sees only itself and earlier weeks.</Box>
      <Box title="2. How well does it fit?">Points met, out of those that could be read. Missing data drops a condition; it never counts as failed. It takes 50 to name a stage.</Box>
      <Box title="3. Is the change real?">A rival must beat the running stage by 10 points, and a change must hold 2 weeks in a row.</Box>
      <Box title="Two moves count at once">From a base, a close above the 20-week high on 1.5x the volume, or a close under the 30-week average and 3% under support.</Box>
      <Box title="Unclassified">Under 35 weeks of prices, no possible stage, confidence under 50, or no trade for 10 days. Each stock says which.</Box>
    </> },
    { label: "Inside Stage 2", node: <>
      <Heading eyebrow="Stage 2" title="How mature the advance is" />
      <p style={{ marginBottom: 10 }}>Checked in this order, so a stock in trouble is never also called Early.</p>
      <Box title="Stage 2 Weakening">Relative strength fell over 4 weeks, and the close is under the 10-week average or relative strength is below 0.</Box>
      <Box title="Late Stage 2">30% or more above the 30-week average. Or, after week 12, weekly MACD below its signal with RSI lower than 4 weeks ago.</Box>
      <Box title="Early Stage 2">Within 12 weeks of coming from Stage 1 or Stage 4.</Box>
      <Box title="Established Stage 2">Everything else: a sustained advance with nothing wrong.</Box>
    </> },
    { label: "The columns", node: <>
      <Heading eyebrow="Reading the table" title="The columns" />
      {COLUMNS.map(([name, text]) => <Box key={name} title={name}>{text}</Box>)}
    </> },
    { label: "The ready-made lists", node: <>
      <Heading eyebrow="Reading the page" title="The ready-made lists" />
      {LISTS.map(([name, text]) => <Box key={name} title={name}>{text}</Box>)}
      <p style={{ fontSize: 12.5, color: SOFT }}>On a stock's chart, shaded bands are past stages. An upward triangle is a breakout, darker when volume confirmed it; a downward one is a breakdown.</p>
    </> },
    { label: "How to use it", node: <>
      <Heading eyebrow="In practice" title="How to use it" />
      {STEPS.map((step, i) => <Box key={step} title={`Step ${i + 1}`}>{step}</Box>)}
    </> },
    { label: "What it does not do", node: <>
      <Heading eyebrow="Limits" title="What it does not do" />
      <Box title="It does not predict much on its own">Tested on all stocks over about two years, Stage 2 stocks beat the Nifty 500 over the next 13 weeks 44% of the time, and Stage 1 stocks 36%. Near a high it was 48%. Fresh moves from Stage 1 to Stage 2 did only 38%. That is one market period, so treat a stage as a description of the trend, not a signal to buy.</Box>
      <Box title="It lags">The 30-week average turns late. A sharp rebound can stay in Stage 1 or Stage 3 for weeks while the price rises.</Box>
      <Box title="It knows nothing about the business">Earnings, debt and valuation are not read here.</Box>
      <Box title="Only as fresh as the data">Stages use the last close and update once a day. Until Friday's close, the current week is provisional.</Box>
      <p style={{ fontSize: 12, color: SOFT }}>Source: Stan Weinstein, Secrets for Profiting in Bull and Bear Markets. The conditions and points are this app's reading of his method.</p>
    </> },
  ];
}

export default function StageGuide({ onClose }: { onClose: () => void }) {
  return <GuideBook label="How the Stage Screener works" pages={pages} onClose={onClose} />;
}
