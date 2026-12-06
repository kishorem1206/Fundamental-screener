// Explanation of the Trendline Pressure page. Rules and numbers mirror backend/app/technical/trendlines/; update them together.
import GuideBook, { Bands, Box, GOLD, Heading, INK, RULE, SOFT, type GuidePage } from "../../shared/components/GuideBook";

const TOPICS: [string, number][] = [["How a line is found", 2], ["A line's life", 3], ["What makes a good line", 4], ["Distance to the line", 5], ["Volume dry-up", 6], ["Accumulation", 7], ["Tightening", 8], ["The Pressure Score", 9], ["The statuses", 10], ["Reading the chart", 11], ["How to use it, and its limits", 12]];

function pages(go: (page: number) => void): GuidePage[] {
  return [
    { label: "Introduction", node: <>
      <Heading eyebrow="Trendline Pressure" title="Understanding this screen" />
      <p style={{ marginBottom: 10 }}>A stock rises strongly, then rests. Each bounce stops lower than the last, so its highs form a falling line. If price keeps pressing that line while it tightens and selling dries up, the line may be about to give way.</p>
      <Box title="What it looks for">Stocks under that line before the breakout: not after it. Your Vadilal chart shows the pattern on weekly candles.</Box>
      <Box title="Weekly and daily">Weekly lines run for months and match your chart. Daily lines are shorter and turn up more often. Switch between them at the top of the page.</Box>
      <Box>A separate read. It feeds no other score. It describes a setup; it does not say the stock will break out. The Does it work? button shows what past setups did.</Box>
    </> },
    { label: "Contents", node: <>
      <Heading eyebrow="Contents" title="In this book" />
      <div style={{ border: `1px solid ${RULE}`, borderRadius: 8, overflow: "hidden" }}>
        {TOPICS.map(([name, page], i) => (
          <button key={name} onClick={() => go(page)} className="w-full text-left" style={{ display: "flex", gap: 10, padding: "5px 12px", borderTop: i ? `1px solid ${RULE}` : undefined, color: INK }}>
            <span style={{ flex: 1 }}>{name}</span><span style={{ color: SOFT }}>{page + 1}</span>
          </button>
        ))}
      </div>
    </> },
    { label: "How a line is found", node: <>
      <Heading eyebrow="Detection" title="How a line is found" />
      <Box title="1. Find the swing highs">A high that beats the 3 candles either side and stands out by at least 1 ATR. It is only known 3 candles later, so nothing uses hindsight.</Box>
      <Box title="2. Join real highs">Each swing high is joined to every lower high after it, as long as no candle's high stands above the line between them. So the major high to A, B and C, and A to B, B to C.</Box>
      <Box title="3. One active line">The strongest confirmed line is active and leads the scanner. A shorter line under it stays a candidate and never replaces it.</Box>
      <Box title="4. Confirmed">A line is confirmed once price has fallen at least 2 ATRs from its last high. Before that it is only a candidate.</Box>
    </> },
    { label: "A line's life", node: <>
      <Heading eyebrow="Lifecycle" title="A line's life" />
      <Bands value="Means" rows={[["Candidate", "Valid, not selected or not confirmed"], ["Active", "The one line the scanner reads"], ["Approaching", "Active, with price within 5%"], ["Broken", "A close above it. Never comes back"], ["Superseded", "Replaced while still unbroken"], ["Retired", "Price fell 40% below it, or a year untouched"]]} />
      <Box title="Breakout">Only a close above the line breaks it. A wick never does, and an unfinished week confirms nothing.</Box>
      <Box title="What comes next">The strongest confirmed line still unbroken takes over. A re-draw through a new high keeps its number. Each date uses only what was known that day.</Box>
    </> },
    { label: "What makes a good line", node: <>
      <Heading eyebrow="Quality" title="What makes a good line" />
      <Box>Quality runs from 0 to 100 and looks only at the line, not the rest of the setup. The number of touches alone cannot win.</Box>
      <Bands value="Points" rows={[["Start: how major the first high is", "up to 30"], ["Touches: 2, 3, or 4 and more", "up to 20"], ["Rejection: how far price fell after each touch", "up to 15"], ["Span: how long it has held", "up to 15"], ["Fit: how tightly touches sit on the line", "up to 10"], ["Recency: how lately it was touched", "up to 10"]]} />
      <p style={{ marginTop: 10, fontSize: 12.5, color: SOFT }}>Two highs sit exactly on the line. A further touch is a swing high just under it, within 0.15 ATR.</p>
    </> },
    { label: "Distance to the line", node: <>
      <Heading eyebrow="Proximity" title="Distance to the line" />
      <Box title="The sum">(Resistance − Price) ÷ Price × 100. The line falls over time, so resistance today is lower than at its last touch.</Box>
      <Bands value="Label" rows={[["0% to 2% below", "Very close"], ["2% to 5% below", "Near"], ["5% to 8% below", "Developing"], ["More than 8% below", "Early formation"], ["Above the line", "Above the line"]]} />
    </> },
    { label: "Volume dry-up", node: <>
      <Heading eyebrow="Volume" title="Volume dry-up" />
      <Box title="The question">Have sellers gone quiet?</Box>
      <Box title="How it is read">The average of the last 5 and 10 bars' volume, against the 50-bar average. Under 0.9x, with down days getting quieter than before, counts as dried up.</Box>
      <Box title="Why it matters">In a healthy rest, few people want to sell. Heavy selling under the line says the opposite.</Box>
      <p style={{ fontSize: 12.5, color: SOFT }}>Dry-up and accumulation are different things, so they are shown separately.</p>
    </> },
    { label: "Accumulation", node: <>
      <Heading eyebrow="Volume" title="Accumulation" />
      <Box title="The question">While price goes sideways, is money still coming in?</Box>
      <Box title="How it is read">Three views of the last 20 bars: OBV direction, the Accumulation/Distribution line, and volume on up days against down days. Averaged into one score, so they are not counted three times. 58 or more counts as positive.</Box>
      <Box title="Improving">The score is more than 5 points higher than 10 bars ago.</Box>
    </> },
    { label: "Tightening", node: <>
      <Heading eyebrow="Price" title="Tightening" />
      <Box title="The question">Are the swings getting smaller?</Box>
      <Box title="How it is read">ATR as a % of price against 50 bars ago, the 10-bar range against the 50-bar range, and how narrow the Bollinger Bands are against their own history. 58 or more counts as tightening.</Box>
      <Box title="Why it matters">Small swings mean buyers and sellers are close to agreeing on price. Moves often start from there.</Box>
    </> },
    { label: "The Pressure Score", node: <>
      <Heading eyebrow="Putting it together" title="The Pressure Score" />
      <Bands value="Weight" rows={[["Trendline quality", "25%"], ["Closeness to the line", "20%"], ["Volume dry-up", "15%"], ["Accumulation", "15%"], ["Tightening", "15%"], ["Relative strength against the Nifty 500", "10%"]]} />
      <Box title="What it means">How good the setup looks, from 0 to 100. It is not the chance of a breakout.</Box>
      <p style={{ fontSize: 12.5, color: SOFT }}>Relative strength comes from the Stage Screener. A part with no data is left out and the others are reweighted.</p>
    </> },
    { label: "The statuses", node: <>
      <Heading eyebrow="Reading the table" title="The statuses" />
      <Bands value="" rows={[["Pre-Breakout: within 5%, rose 20%+ first, tightening, dried up, accumulating", ""], ["Developing: within 8%, quality 40+", ""], ["Early Formation: more than 8% below", ""], ["Breaking Out: closed above, not yet confirmed", ""], ["Breakout Confirmed: closed above on 1.5x volume, strong candle", ""], ["Failed Breakout: closed back under the line", ""], ["Extended: well above, or no longer recent", ""], ["Invalidated: closed under the pattern's lows", ""]]} />
      <p style={{ marginTop: 10, fontSize: 12.5, color: SOFT }}>Only a close counts. A candle that pokes through and falls back is not a breakout.</p>
    </> },
    { label: "Reading the chart", node: <>
      <Heading eyebrow="The chart" title="Reading the chart" />
      <Box title="The lines">The solid line is the active one, dashed where it runs on past today, with numbered touches. Grey dashed lines ended, and a triangle marks where one broke. Candidates and All lines add the rest.</Box>
      <Box title="Adjust line">Drag two handles to draw your own. It is saved for you, and the status and score still use the detected line.</Box>
      <Box title="EMAs">Daily shows 20, 50 and 200. Weekly shows 10, 20 and 40, about the same spans. Price above the longer two is the healthier place to be under a line.</Box>
      <Box title="Below the price">Volume with its 20-bar average, OBV, RSI and MACD, all on the same dates.</Box>
    </> },
    { label: "How to use it, and its limits", node: <>
      <Heading eyebrow="In practice" title="How to use it, and its limits" />
      <Box title="Using it">Start with Pre-Breakout. Keep Stage 1 or 2 with the Stage filter, and open the chart to check the line looks right to you. Then check the business on the Combined Score page.</Box>
      <Box title="It can miss fast moves"><span>Vadilal sat about 14% under its line two weeks before its May 2026 breakout, then jumped. A move like that never shows as Pre-Breakout.</span></Box>
      <Box title="What the test found">So far, setups have not clearly beaten an ordinary stock, and a higher score has not meant better returns. Treat this as a list of charts worth looking at.</Box>
      <p style={{ fontSize: 12, color: GOLD }}>Prices update once a day. An unfinished week counts as a weekly candle until Friday's close.</p>
    </> },
  ];
}

export default function TrendlineGuide({ onClose }: { onClose: () => void }) {
  return <GuideBook label="How Trendline Pressure works" pages={pages} onClose={onClose} />;
}
