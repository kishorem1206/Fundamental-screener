// Explanation of the Market Structure page. Rules mirror backend/app/markets/structure/; update them together.
import GuideReader from "../../../daylight/GuideReader";
import { Bands, Box, Heading, type GuidePage } from "../../../shared/components/GuideBook";

function pages(): GuidePage[] {
  return [
    { label: "Introduction", node: <>
      <Heading eyebrow="Market Structure" title="Understanding this screen" />
      <p style={{ marginBottom: 10 }}>This page looks at the market before individual stocks: is it healthy, and where is money moving?</p>
      <Box title="Two separate questions">Relative strength asks if a group is beating the market. Price state asks if its own price is rising. A group can lead while falling, if the market falls faster.</Box>
      <Box>A separate read. It feeds no score, gate or decision. Other pages show it and can filter on it.</Box>
    </> },
    { label: "Relative strength", node: <>
      <Heading eyebrow="Relative strength" title="RS-Ratio and RS-Momentum" />
      <Box title="RS line">The index divided by the benchmark.</Box>
      <Box title="RS-Ratio">100 × the RS line ÷ its 20-bar average. Above 100, the index is ahead of its own recent relative level.</Box>
      <Box title="RS-Momentum">100 × RS-Ratio ÷ its 10-bar average. Above 100, that lead is growing.</Box>
      <Box title="Why these windows">They came closest to the reference site's published values. They are short, so daily readings change often. Weekly is calmer.</Box>
    </> },
    { label: "Quadrants", node: <>
      <Heading eyebrow="Rotation" title="The four quadrants" />
      <Bands value="Means" rows={[["Leading", "Ratio above 100, momentum above 100"], ["Weakening", "Ratio above 100, momentum below 100"], ["Lagging", "Ratio below 100, momentum below 100"], ["Improving", "Ratio below 100, momentum above 100"]]} />
      <Box title="Reading a trail">The dot is today and the line is the path to it. Groups often turn clockwise: Improving, Leading, Weakening, Lagging. It is a tendency, not a rule.</Box>
    </> },
    { label: "Price state", node: <>
      <Heading eyebrow="Price" title="Price state" />
      <Bands value="Rule" rows={[["Breakout", "Closed above the 55-day high within 5 days"], ["Breakdown", "Closed below the 55-day low within 5 days"], ["Uptrend", "Above rising averages, higher swing lows"], ["Downtrend", "Below averages, lower swing highs"], ["Pullback", "Under the 50-day, above a rising 200-day"], ["Consolidation", "Anything else"]]} />
    </> },
    { label: "Opportunity", node: <>
      <Heading eyebrow="Reading the table" title="Opportunity" />
      <Bands value="Means" rows={[["Emerging Leader", "Improving, with a rising ratio and a rising price"], ["Leading", "Leading, and price is not breaking down"], ["Weakening Leader", "Still ahead, losing momentum"], ["Improving", "Behind, momentum turning up"], ["Lagging", "Behind, ratio under 98"], ["Avoid / Underperforming", "Lagging, and price falling"], ["Consolidating", "Near the benchmark, no clear trend"]]} />
      <Box>This describes a group, and it is not advice on any stock.</Box>
    </> },
    { label: "Breadth", node: <>
      <Heading eyebrow="Participation" title="Market breadth" />
      <Box title="The question">Are most stocks taking part, or only a few large ones?</Box>
      <Box title="What it counts">Stocks rising and falling, stocks above their 20, 50, 150 and 200-day averages, and new 52-week highs and lows.</Box>
      <Box title="Bullish and bearish participation">Bullish means above both the 50 and 200-day averages. Bearish means below both.</Box>
    </> },
    { label: "Limits", node: <>
      <Heading eyebrow="In practice" title="Limits" />
      <Box title="Short windows">Daily quadrants change often: the History tab shows how quickly they reverse.</Box>
      <Box title="Today's members">Past breadth for an index uses today's members, because membership is stored only from October 2026. All Stocks does not depend on membership.</Box>
      <Box title="Short history">About three years of prices is one market period. Delisted stocks are missing.</Box>
    </> },
  ];
}

export default function MarketGuide({ onClose, at }: { onClose: () => void; at?: string }) {
  return <GuideReader at={at} label="How Market Structure works" pages={pages} onClose={onClose} />;
}
