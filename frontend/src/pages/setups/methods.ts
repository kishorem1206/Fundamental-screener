// What is different about each setup method: its name and words, its own figures on the card, in the table and beside the
// chart, the limits a person can change, and the text of "How it works". A new method is one entry here.
import { PHASE_INFO } from "./CycleMap";
import type { Average, Candle, CyclePart, Limits, Phase, SetupId, SetupRow, SetupStatus } from "./setupsApi";
import { day, dipsText, inr, n1, signed, STATUS_INFO, type Editable } from "./setupsView";

/** A column only this method has. `up`: the smallest first when it is picked. */
export interface Column { key: string; label: string; title: string; sort: (r: SetupRow) => number | string; cell: (r: SetupRow) => string; tip?: (r: SetupRow) => string; up?: boolean; /** a second line in the cell */ under?: (r: SetupRow) => string }
type Fact = [label: string, value: string, title?: string];
type Rule = [title: string, text: string];
export interface Method {
  name: string; about: string;
  hints: Partial<Record<SetupStatus | "NONE", string>>;
  averages: { key: Average; name: string }[]; mini: number;      // `mini`: which of them the small chart draws
  chart: string;                                                 // what the chart marks beside the rest, its level and the stop
  level: string; stop: (l: Limits) => string;                    // what each of the two is
  ownLimits: string;                                             // "Under your limits for …"
  table: string;                                                 // the title of the full table
  course?: boolean;                                              // named after a course, not a trader
  fall?: boolean;                                                // it reads a pullback, not a rest
  rise: string;                                                  // what "Rise before" is measured from
  card: (r: SetupRow) => Fact[]; lines: (r: SetupRow | ReadingOnly, l: Limits) => Fact[]; columns: Column[];
  cardNote?: (r: SetupRow) => string;                            // under the card's own figures: the period they are for
  editable: Editable[];
  checkHeads?: Record<string, string>; ruleHeads?: Record<string, string>;      // a heading over the check (by key) or the rule (by title) that opens a part
  idea: string; rules: (l: Limits) => Rule[]; test: string; note: string; needed: number;
}
type ReadingOnly = Omit<SetupRow, "stock_id" | "symbol" | "name" | "sector" | "industry" | "market_cap" | "cap" | "indexes">;

const RS_TITLE = "1 to 99: price change over a year against every other stock, the last three months counting double";
const rsColumn: Column = { key: "rs", label: "RS Rating", title: RS_TITLE, sort: (r) => r.rs ?? 0, cell: (r) => String(r.rs ?? "—") };
const everyStock = (own: (string | false)[]): Rule => { const o = own.filter(Boolean); return ["Every stock", o.length ? `Of all NSE stocks, those with ${o.join(" and ")}, as you set it.` : "All NSE stocks are considered, whatever they cost and however much they move or trade. A stock needs 81 sessions of prices to be read. You can narrow this under Limits."]; };
const tradedAndPrice = (l: Limits): Rule => everyStock([l.min_value_cr > 0 && `₹${n1(l.min_value_cr, 1)} crore or more traded on a middle day`, l.min_price > 0 && `a price of ₹${n1(l.min_price, 0)} or more`]);
const SCORE: Rule = ["The score", "Up to 70 points for the checks passed and up to 30 for the length of the rest: the longer the wait, the more points. It decides the order of the list. The past results below show how it did."];
const TRADED: Editable = { key: "min_value_cr", label: "Traded a day at least", unit: "₹ Cr", main: true }, PRICE: Editable = { key: "min_price", label: "Price at least", unit: "₹" },
  REST: Editable = { key: "min_base", label: "Rest at least", unit: "sessions", whole: true }, NEAR: Editable = { key: "near_pct", label: "Ready within", unit: "% of the level" };

const SHORT_SHAPE: Record<string, string> = { shrinking: "Shrinking", cup: "Cup", box: "Box", flag: "Flag", triangle: "Triangle" };
const SHAPE: Record<string, string> = { shrinking: "Shrinking pullbacks", cup: "Cup with handle", box: "Flat box", flag: "Flag", triangle: "Triangle" };

export const PHASE_NAME: Record<Phase, string> = { reversal: "Reversal extension", pop: "Wedge pop", crossback: "EMA crossback", base: "Base n' break", up: "Uptrend", exhaustion: "Exhaustion", drop: "Wedge drop", crossback_down: "Crossback, down", base_down: "Base, down", down: "Downtrend" };
const PHASE_ORDER = Object.keys(PHASE_NAME) as Phase[], KIND = { pop: "Wedge pop", crossback: "EMA crossback", base: "Base n' break" } as Record<string, string>;
export const CANDLE: Record<Candle, string> = { tail: "Demand tail", gap: "Gap-down reversal", reversal: "Upside reversal", inside: "Inside day", tight: "Tight day", trigger: "Trigger bar", shakeout: "Shakeout tail" };
export const CYCLE_PART: Record<CyclePart, string> = { "1": "Phase 1, a base", "1L": "Phase 1, late", "2E": "Phase 2, early", "2": "Phase 2, uptrend", "3": "Phase 3, a top", "4": "Phase 4, downtrend" };
const partOf = (r: Pick<SetupRow, "cycle">) => (r.cycle ? CYCLE_PART[r.cycle] : "too new to say");
const candleOf = (r: Pick<SetupRow, "candle" | "kind">) => (r.candle && r.kind ? CANDLE[r.kind as Candle] : "none yet"), heldAt = (r: Pick<SetupRow, "held">) => (r.held ? r.held.name.replace(" average", "") : "—");
const dipOf = (g: number) => (Math.abs(g) < 0.05 ? "its low touched it" : `its low ${n1(Math.abs(g))}% ${g < 0 ? "under" : "above"} it`);
/** "quarter to 30 Sep 2026": the growth figures are never shown without it. */
export const quarterOf = (r: Pick<SetupRow, "growth">) => (r.growth ? `quarter to ${day(r.growth.quarter)}` : "");
const profitGrowth = (r: Pick<SetupRow, "growth">) => { const g = r.growth; return !g ? "—" : g.turned ? "from a loss" : !g.profit ? "a loss" : signed(g.profit_growth, 0); };

export const METHODS: Record<SetupId, Method> = {
  qullamaggie: {
    name: "Qullamaggie breakout", about: "A strong rise, a tight rest, then a close above it", hints: {},
    averages: [{ key: "ema10", name: "10-day" }, { key: "ema20", name: "20-day" }, { key: "sma50", name: "50-day" }], mini: 1, chart: "",
    level: "The highest high of the rest", stop: () => "The breakout day's low, or the low of the last three sessions before one", ownLimits: "daily range or traded value", table: "Every stock with a strong rise behind it",
    rise: "From the lowest low of the three months before the rest",
    card: () => [], lines: () => [],
    columns: [
      { key: "signs", label: "Tightness", title: "Higher lows, smaller ranges, quieter volume", sort: (r) => r.signs ?? 0, cell: (r) => `${r.signs} of 3`, tip: (r) => `Higher lows: ${r.checks.higher_lows ? "yes" : "no"} · smaller ranges: ${r.checks.tighter ? "yes" : "no"} · quieter volume: ${r.checks.quieter ? "yes" : "no"}` },
      { key: "adr", label: "Daily range", title: "Average over 20 sessions", sort: (r) => r.adr_pct, cell: (r) => `${n1(r.adr_pct)}%` }],
    editable: [
      { key: "min_move_pct", label: "Rise before the rest at least", unit: "%", main: true }, { key: "min_adr_pct", label: "Average daily range at least", unit: "%", main: true }, TRADED, REST,
      { key: "min_signs", label: "Tightness signs at least", unit: "of 3", whole: true }, NEAR],
    checkHeads: { prior_move: "The rise and the trend", base_length: "The rest", near_level: "Near the level" },
    ruleHeads: { "A strong rise": "The rise and the trend", "A rest of two weeks to two months": "The rest", "The level": "The breakout" },
    idea: "A stock rises fast, then rests in a narrow range while the averages catch up. The screen finds that rest, marks the top of it, and shows when the price closes above.",
    rules: (l) => [
      everyStock([l.min_adr_pct > 0 && `an average daily range of ${n1(l.min_adr_pct)}% or more`, l.min_value_cr > 0 && `₹${n1(l.min_value_cr, 1)} crore or more traded on a middle day`]),
      ["A strong rise", `Up ${n1(l.min_move_pct, 0)}% or more from the lowest low of the three months before the rest.`],
      ["In a rising trend", "Above the 10- and 20-day exponential averages and the 50-day average, and above a rising 200-day one. A recent listing is judged on the shorter ones."],
      ["A rest of two weeks to two months", `${l.min_base} to ${l.max_base} sessions${l.short_base < l.min_base ? `, or ${l.short_base} to ${l.min_base - 1} when very tight (all three signs in rule 5)` : ""}, that keep at least ${Math.round(l.min_held * 100)}% of the rise. It begins when the price first comes within one average daily range of its top.`],
      ["The rest gets tighter", `At least ${l.min_signs} of three signs: higher lows, daily ranges at most ${Math.round(l.tight_ratio * 100)}% of the earlier ones, and volume at most ${Math.round(l.dry_ratio * 100)}% of its 50-day average.`],
      ["The level", `The highest high of the rest, known the evening before. Within ${n1(l.near_pct, 0)}% below it a stock is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions.`],
      SCORE],
    test: "out at that day's low or at the first close under the 20-day average.", note: "The tightness table also counts breakouts with too few signs, which the screen leaves out.", needed: 81 },

  minervini: {
    name: "Minervini VCP", about: "A leader in an uptrend whose pullbacks shrink, then a close above the last one",
    hints: { READY: "Every rule of the pattern is met and the price is just under the level", BUILDING: "A leader in an uptrend with a pullback behind it, but the pattern is not complete",
      RISING: "A leader in an uptrend with no pullback yet, or already past its level", NONE: "Not in an uptrend, not a leader, or no strong rise before" },
    averages: [{ key: "sma50", name: "50-day" }, { key: "sma150", name: "150-day" }, { key: "sma200", name: "200-day" }], mini: 0, chart: "Slanted lines: the pullbacks.",
    level: "The high the last pullback began from", stop: (l) => `The low of the last pullback, or ${n1(l.max_risk_pct, 0)}% down if that is nearer`, ownLimits: "price or traded value", table: "Every leader in an uptrend",
    rise: "From the lowest low of the six months before the rest",
    card: (r) => [["Pullbacks", dipsText(r)], ["RS Rating", String(r.rs ?? "—")]],
    lines: (r) => [["Pullbacks", dipsText(r), "How deep each one was, first to last"], ["RS Rating", String(r.rs ?? "—"), RS_TITLE]],
    columns: [
      { key: "dips", label: "Pullbacks", title: "How deep each one was, first to last; sorted by the last one", sort: (r) => r.dips?.[r.dips.length - 1]?.depth_pct ?? 1e9, cell: (r) => (r.dips?.length ? dipsText(r, 3) : "none yet"), tip: (r) => dipsText(r), up: true }, rsColumn],
    editable: [
      { key: "min_rs", label: "RS Rating at least", unit: "of 99", main: true, whole: true }, { key: "max_last_pct", label: "Last pullback at most", unit: "%", main: true }, TRADED, REST,
      { key: "min_dips", label: "Pullbacks at least", unit: "number", whole: true }, { key: "min_move_pct", label: "Rise before the rest at least", unit: "%" }, PRICE, NEAR],
    checkHeads: { averages_in_order: "The trend and the leader", prior_move: "The rest and its pullbacks", level_unbroken: "Near the level" },
    ruleHeads: { "In a rising trend": "The trend and the leader", "A strong rise": "The rest and its pullbacks", "The level": "The breakout" },
    idea: "VCP stands for volatility contraction pattern. A leading stock rests, and each pullback is smaller than the one before; the method reads that as sellers running out. The screen measures the pullbacks, marks the top of the last one, and shows when the price closes above.",
    rules: (l) => [
      tradedAndPrice(l),
      ["In a rising trend", `The price is above its 50-day average, that one above the 150-day and that one above the 200-day, all three rising. The price is within ${n1(l.below_high_pct, 0)}% of its high of a year and at least ${n1(l.above_low_pct, 0)}% above its low.`],
      ["A leader", `An RS Rating of ${l.min_rs} or more, the same figure as on the CANSLIM page: the price change over a year against every other stock, with the last three months counting double. A stock listed for under a year has none, and that check is left out.`],
      ["A strong rise", `Up ${n1(l.min_move_pct, 0)}% or more from the lowest low of the six months before the rest.`],
      [l.min_base === 10 ? "A rest of two weeks or more" : "A long enough rest", `${l.min_base} to ${l.max_base} sessions. The longer, the higher the score. It begins when the price first comes within one average daily range of its top.`],
      ["Pullbacks that shrink", `At least ${l.min_dips}, each smaller than the one before and each low higher than the last. The first is ${n1(l.max_first_pct, 0)}% or less, the last ${n1(l.max_last_pct, 0)}% or less. A fall counts from ${n1(l.dip_ranges, 2)} average daily ranges (at least ${n1(l.min_dip_pct, 0)}%), and it is over once half of it is won back.`],
      ["The level", `The high the last pullback began from, known the evening before. Within ${n1(l.near_pct, 0)}% below it a stock is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions.`],
      ["Signs that are shown but not needed", `Volume since the last pullback at most ${Math.round(l.dry_ratio * 100)}% of its 50-day average, a last low within ${n1(l.max_risk_pct, 0)}% of the level, and volume on the breakout day of ${l.volume_ratio} times the average or more.`],
      SCORE],
    test: "out at the last pullback's low (8% down at most) or at the first close under the 50-day average. That last rule is ours: the sources name none.",
    note: "The split by whether each pullback was smaller also counts breakouts where they were not, which the screen leaves out.", needed: 81 },

  livermore: {
    name: "Livermore pivot", about: "A stock stronger than the market goes quiet inside its rest, then closes above the quiet area",
    hints: { READY: "Quiet in a narrow area of its rest, with the price just under the top of that area", BREAKOUT: "Closed above the narrow area in the last few sessions and is still above it", BUILDING: "In a longer rise, stronger than the market and resting, but not every rule is met",
      RISING: "In a longer rise and stronger than the market, but with no rest of two weeks yet, or already past its level", NONE: "Not in a longer rise, or weaker than the market" },
    averages: [{ key: "ema10", name: "10-day" }, { key: "ema21", name: "21-day" }, { key: "sma200", name: "200-day" }], mini: 1, chart: "Outlined box: the narrow area.",
    level: "The pivotal point: the top of the last narrow area", stop: (l) => `The low of the narrow area, or ${n1(l.max_risk_pct, 0)}% down if that is nearer`, ownLimits: "price or traded value", table: "Every stock in a longer rise that beats the market",
    rise: "From the lowest low of the six months before the rest",
    card: (r) => [["Narrow area", r.area ? `${n1(r.area.width_pct)}% wide` : "none yet"], ["Shape", SHORT_SHAPE[r.shape ?? ""] ?? "—"]],
    lines: (r) => [["Narrow area", r.area ? `₹${inr(r.area.low)} to ₹${inr(r.area.top)}` : "none yet", r.area ? `${day(r.area.start)} to ${day(r.area.end)}, ${n1(r.area.width_pct)}% from low to high` : undefined], ["Shape of the rest", SHAPE[r.shape ?? ""] ?? "none it knows"],
      ["3 months against Nifty 500", `${signed(r.against?.own_3m)} / ${signed(r.against?.market_3m)}`, "The stock, then the index"], ["Its industry", r.group_pct == null ? "—" : `${n1(r.group_pct, 0)}% rising`, "Share of its stocks above their 50-day average"]],
    columns: [
      { key: "area", label: "Narrow area", title: "Sessions in the last narrow area, and its width from low to high; sorted by width", sort: (r) => r.area?.width_pct ?? 1e9, cell: (r) => (r.area ? `${r.area.sessions} · ${n1(r.area.width_pct)}%` : "none yet"), tip: (r) => (r.area ? `₹${inr(r.area.low)} to ₹${inr(r.area.top)}` : ""), up: true },
      { key: "shape", label: "Shape", title: "The shape the whole rest made", sort: (r) => SHAPE[r.shape ?? ""] ?? "zz", cell: (r) => SHORT_SHAPE[r.shape ?? ""] ?? "—", tip: (r) => SHAPE[r.shape ?? ""] ?? "None the method knows", up: true },
      { key: "ahead", label: "3 months", title: "The stock's change over three months; point at it for the Nifty 500's", sort: (r) => r.against?.own_3m ?? -1e9, cell: (r) => signed(r.against?.own_3m, 0), tip: (r) => `Nifty 500 ${signed(r.against?.market_3m)}` }],
    editable: [
      { key: "tight_ranges", label: "Narrow area at most", unit: "daily ranges", main: true }, { key: "max_risk_pct", label: "Reference stop at most", unit: "% away", main: true }, TRADED, REST,
      { key: "min_tight", label: "Narrow area at least", unit: "sessions", whole: true }, { key: "warning_days", label: "No warning candle for", unit: "sessions", whole: true }, PRICE, NEAR],
    checkHeads: { rising_200: "The trend and the market", base_length: "The rest and its narrow area", near_level: "Near the pivotal point" },
    ruleHeads: { "In a longer rise": "The trend and the market", "A quiet, narrow area": "The rest and its narrow area", "The pivotal point": "The breakout" },
    idea: "Jesse Livermore waited for what he called the pivotal point: the price at which a leading stock that has gone quiet starts to move again. It often lies inside the rest, below its highest high. The screen looks for the quiet area, marks its top, and shows when the price closes above. One warning candle is enough to wait.",
    rules: (l) => [
      tradedAndPrice(l),
      ["In a longer rise", "Above its 200-day average, and that average is higher than 20 sessions ago. A recent listing has no such average, and the check is left out."],
      ["Stronger than the market", "It did better than the Nifty 500 over the last three months, or already over the last month."],
      [l.min_base === 10 ? "A rest of two weeks or more" : "A long enough rest", `${l.min_base} to ${l.max_base - 1} sessions, in one of five shapes: pullbacks that shrink, a cup with a handle, a flat box, a flag after a fast rise, or a triangle. How each is measured is our choice.`],
      ["A quiet, narrow area", `The last ${l.min_tight} to ${l.max_tight} sessions lie within ${l.tight_ranges} average daily ranges, in the upper half of the rest. The rest also has rising lows, or volume in the narrow area at most ${Math.round(l.dry_ratio * 100)}% of the 50-day average.`],
      ["No warning candle", `In the last ${l.warning_days} sessions no wide fall, no gap down and no new high that closed near the day's low, on ${l.heavy_volume} times the usual volume or more.`],
      ["The pivotal point", `The top of the narrow area, known the evening before. Within ${n1(l.near_pct, 0)}% below it a stock is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions. The narrow area's low must be within ${n1(l.max_risk_pct, 0)}%.`],
      ["Shown but not needed", `Whether ${n1(l.min_group_pct, 0)}% or more of its industry's stocks are above their 50-day average, volume on the breakout day of ${l.volume_ratio} times the average, and where the Nifty 500 stands against its 200-day average.`],
      SCORE],
    test: "out at the narrow area's low (10% down at most) or at the first close under the 21-day average.",
    note: "The tables by warning candle, shape and quiet signs also count breakouts that miss one of those rules, which the screen leaves out.", needed: 81 },

  zanger: {
    name: "Zanger momentum", about: "Profit and sales up by half or more, a leading stock, a tight rest, then a close above it on twice the volume",
    hints: { READY: "Growth, trend and rest all meet the method, with the price just under the level", BUILDING: "A leader in an uptrend and resting, but not every rule is met. Often it is the growth",
      RISING: "A leader in an uptrend, but with no long enough rest yet, or already past its level", NONE: "Not among the leaders, or not in an uptrend" },
    averages: [{ key: "sma50", name: "50-day" }, { key: "sma150", name: "150-day" }, { key: "sma200", name: "200-day" }], mini: 0, chart: "",
    level: "The top of the rest, or of its handle", stop: (l) => `The low of the rest or its handle, or ${n1(l.max_risk_pct, 0)}% down if that is nearer`, ownLimits: "price or traded value", table: "Every leader in an uptrend",
    rise: "From the lowest low of the six months before the rest",
    card: (r) => [["Profit growth", profitGrowth(r)], ["Sales growth", signed(r.growth?.sales_growth, 0)]], cardNote: quarterOf,
    lines: (r) => [["Profit per share", profitGrowth(r), "The newest quarter against the same one a year before"], ["Sales", signed(r.growth?.sales_growth, 0), "The newest quarter against the same one a year before"],
      ["Quarter", r.growth ? `to ${day(r.growth.quarter)}` : "not known", r.growth ? `Counted from ${day(r.growth.public)}` : undefined], ["RS Rating", String(r.rs ?? "—"), RS_TITLE],
      ["Handle", r.handle ? `${n1(r.handle.depth_pct)}% deep` : "none", r.handle ? `The last pullback, from ₹${inr(r.handle.high)} on ${day(r.handle.start)}` : "No pullback in the upper part of the rest"]],
    columns: [
      { key: "profit", label: "Profit", title: "Profit per share, the newest quarter against the same one a year before", sort: (r) => (r.growth?.turned ? 1e6 : r.growth?.profit_growth ?? -1e9), cell: profitGrowth, tip: (r) => (r.growth ? `Quarter to ${day(r.growth.quarter)}` : "Not known"), under: quarterOf },
      { key: "sales", label: "Sales", title: "Sales, the newest quarter against the same one a year before", sort: (r) => r.growth?.sales_growth ?? -1e9, cell: (r) => signed(r.growth?.sales_growth, 0) }, rsColumn],
    editable: [
      { key: "min_growth_pct", label: "Profit and sales growth at least", unit: "%", main: true }, { key: "min_rs", label: "RS Rating at least", unit: "of 99", main: true, whole: true }, TRADED, REST,
      { key: "max_tight_pct", label: "Rest or last pullback at most", unit: "% deep" }, { key: "max_risk_pct", label: "Reference stop at most", unit: "% away" }, PRICE, NEAR],
    checkHeads: { growth: "The company's results", averages_in_order: "The chart: trend and leader", base_length: "The chart: the rest" },
    ruleHeads: { "A fast-growing company": "The company's results", "In a rising trend": "The chart: trend and leader", "Tight, with rising lows": "The chart: the rest and the breakout" },
    idea: "Dan Zanger looks for fast-growing companies whose shares already lead the market, and waits for them to rest in a tight pattern. The move that counts comes on heavy volume. This is the only method here that reads the company's results, so a stock can have the whole chart and still not be Ready.",
    rules: (l) => [
      tradedAndPrice(l),
      ["A fast-growing company", `Profit per share and sales both up ${n1(l.min_growth_pct, 0)}% or more in the newest quarter against the same one a year before. A profit after a loss counts as grown. When the growth is not known, the stock is never Ready.`],
      ["In a rising trend", "The 50-day average above the 150-day, that one above the 200-day, and the price above its 50-day average."],
      ["A leader", `An RS Rating of ${l.min_rs} or more, the same figure as on the CANSLIM page. A stock listed for under a year has none, and that check is left out.`],
      [l.min_base === 10 ? "A rest of two weeks or more" : "A long enough rest", `${l.min_base} to ${l.max_base - 1} sessions${l.short_base < l.min_base ? `. A shorter one of ${l.short_base} to ${l.min_base - 1} counts only as a flag: after a rise of ${n1(l.pole_pct, 0)}% within a month` : ""}.`],
      ["Tight, with rising lows", `The whole rest, or its last pullback, is ${n1(l.max_tight_pct, 0)}% deep or less, and the lows of its later half are higher than those of the earlier half.`],
      ["The level", `The top of the rest. When the last pullback began in the upper third of the rest, that pullback is the handle and its high is the level. Within ${n1(l.near_pct, 0)}% below it a stock is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions.`],
      ["Shown but not needed", `Volume later in the rest at most ${Math.round(l.dry_ratio * 100)}% of its 50-day average, volume on the breakout day of ${l.volume_ratio} times the average or more, and where the Nifty 500 stands against its 50-day average.`],
      SCORE],
    test: "out at the low of the rest or handle (8% down at most) or at the first close back under the level or the 50-day average.",
    note: "Most quarterly results in the app begin in 2024, so the test covers few breakouts. The split by growth also counts breakouts without fast growth, which the screen leaves out.", needed: 81 },

  kell: {
    name: "Kell price cycle", about: "Where a stock is in its price cycle, and the leaders at one of the three points on the way up where the method acts",
    hints: { READY: "A leader at one of the three points, with every rule met and the price just under the level", BUILDING: "A leader at one of the three points, but not every rule is met", RISING: "A leader on the way up, between two of those points",
      BREAKOUT: "Closed above the level of one of the three points in the last few sessions and is still above it", NONE: "Not a leader, or on the way down. Its place in the cycle is still shown" },
    averages: [{ key: "ema10", name: "10-day" }, { key: "ema20", name: "20-day" }, { key: "sma50", name: "50-day" }], mini: 1, chart: "Names: the points of the cycle as they were reached. Outlined box: what the level is read from. Before a wedge pop the band begins at the low of the fall.",
    level: "The price the next point of the cycle has to close above", stop: (l) => `The low of the last week, or of the pullback, or ${n1(l.max_risk_pct, 0)}% down if that is nearer`, ownLimits: "price or traded value", table: "Every leader on the way up, or turning",
    rise: "From the lowest low of the six months before to the top the fall or the rest began from",
    card: (r) => [["Point", KIND[r.kind ?? "base"]], ["From 10-day", signed(r.from_average_pct)]],
    lines: (r) => [["Phase", r.phase ? PHASE_NAME[r.phase] : "—", r.phase ? PHASE_INFO[r.phase].hint : undefined], ["In it since", r.phase_since ? day(r.phase_since) : "—"], [r.breakout ? "Closed above" : "Next point", KIND[r.kind ?? "base"], "The point of the cycle the level belongs to"], ["RS Rating", String(r.rs ?? "—"), RS_TITLE],
      ["From its 10-day average", signed(r.from_average_pct)], ["Last week, high to low", `${n1(r.week_ranges)} daily ranges`, "The usual week spans about 2.2 average daily ranges"], ...(r.heavy_volume == null ? [] : [["Volume at the low", `${n1(r.heavy_volume)}×`, "Against the 50-day average. The method likes heavy selling at a low"] as Fact])],
    columns: [
      { key: "phase", label: "Phase", title: "Where the stock is in its price cycle now", sort: (r) => (r.phase ? PHASE_ORDER.indexOf(r.phase) : 99), cell: (r) => (r.phase ? PHASE_NAME[r.phase] : "—"), tip: (r) => (r.phase ? `${PHASE_INFO[r.phase].hint}. Since ${day(r.phase_since)}` : ""), up: true }, rsColumn,
      { key: "ext", label: "From 10-day", title: "How far the price is from its 10-day exponential average", sort: (r) => r.from_average_pct ?? 0, cell: (r) => signed(r.from_average_pct) },
      { key: "week", label: "Week", title: "The last five sessions from high to low, in average daily ranges: the smaller, the tighter", sort: (r) => r.week_ranges ?? 1e9, cell: (r) => `${n1(r.week_ranges)}×`, up: true }],
    editable: [
      { key: "min_rs", label: "RS Rating at least", unit: "of 99", main: true, whole: true }, { key: "tight_ranges", label: "Last week at most", unit: "daily ranges", main: true }, TRADED, REST,
      { key: "stretch_pct", label: "Far from the average from", unit: "%" }, { key: "close_ranges", label: "From the 10-day average at most", unit: "daily ranges" }, { key: "max_risk_pct", label: "Reference stop at most", unit: "% away" }, PRICE, NEAR],
    checkHeads: { leader: "The leader and its place in the cycle", rested: "The point it stands at", longer_trend: "Beside the setup" },
    ruleHeads: { "Wedge pop": "The three points on the way up, in their order", "Tight and close": "What is asked at each of them", "Far from the average": "The rest of the cycle", "Ready and breaking out": "The breakout" },
    idea: "Oliver Kell reads prices as a cycle that repeats: a last fall, a turn, a rise in steps, a blow-off, and the same steps down again. The screen places every stock in that cycle and shows the leaders at the three points on the way up where the method acts: the wedge pop, the EMA crossback and the base n' break.",
    rules: (l) => [
      tradedAndPrice(l),
      ["A leader", `An RS Rating of ${l.min_rs} or more, the same figure as on the CANSLIM page. A stock listed for under a year has none, and that check is left out. The phase is read for every stock, leader or not.`],
      ["Wedge pop", `After a fall whose low is ${l.off_low} or more sessions old: the first close above both the 10- and 20-day exponential averages and above the highs of the last ${l.pivot_sessions} sessions.`],
      ["EMA crossback", `After a pop and a move away, the first return to those averages. The level is the high of the pullback's lowest day; the pullback has ${l.touch_days} sessions to turn up.`],
      ["Base n' break", `${l.min_base} or more sessions sideways while the averages catch up, then a close above the highest high of that rest. It can come again and again in one rise.`],
      ["Tight and close", `Before a pop or a break the last ${l.tight_sessions} sessions span at most ${l.tight_ranges} average daily ranges. At all three points the price is within ${l.close_ranges === 1 ? "one average daily range" : `${l.close_ranges} average daily ranges`} of its 10-day average.`],
      ["Far from the average", `An exhaustion extension is ${n1(l.stretch_pct, 0)}% or ${l.stretch_ranges} average daily ranges above the 10-day average, whichever comes first, at the highest price of a month. A reversal extension is the same below it, from ${l.drop_ranges} ranges.`],
      ["The way down", "The same points turned over: a wedge drop, a crossback from below, a base n' break downwards. They are shown and never make a stock Ready."],
      ["Ready and breaking out", `Within ${n1(l.near_pct, 0)}% below the level of its point a leader is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions.`],
      ["Shown but not needed", `Price above its 50- and 200-day averages, profit and sales above a year before, volume on the breakout day of ${l.volume_ratio} times the average, and where the Nifty 500 stands against its 20-day average.`],
      SCORE],
    test: "out at the low of the last week or of the pullback (8% down at most) or at the first close under both the 10- and 20-day averages.",
    note: "The tables by RS Rating and by a tight week also count breakouts that miss those rules, which the screen leaves out. We also looked at all ten phases by themselves: over the next 20 sessions stocks in each did about as well as the average stock, within half a point. So the phase describes a chart; it has not told what comes next.", needed: 81 },

  harris: {
    name: "Harris pullback", about: "A leader that has fallen back to a level it held before, where one candle shows the selling pause", fall: true,
    hints: { READY: "A leader back at a level it held before, with a candle in the last three sessions that shows the selling pausing or being taken up", BREAKOUT: "Closed above that candle's high in the last few sessions, and not under its low since", BUILDING: "A leader back at a level it held before, but without such a candle, or with one too wide",
      RISING: "A leader in an uptrend that has not pulled back, or is between two levels", EXTENDED: "Closed above the candle in the last few sessions and is already far above it", FAILED: "Closed above the candle's high, then under its low", NONE: "Not a leader, or not above a rising 50-day average" },
    averages: [{ key: "ema10", name: "10-day" }, { key: "ema21", name: "21-day" }, { key: "sma50", name: "50-day" }], mini: 1, chart: "Outlined box: the candle.",
    level: "The high of the candle, or of the last day while there is none", stop: (l) => `The low of the candle, or ${n1(l.max_risk_pct, 0)}% down if that is nearer`, ownLimits: "price or traded value", table: "Every leader in an uptrend",
    rise: "From the lowest low of the six months before the high",
    card: (r) => [["Candle", candleOf(r)], ["At", heldAt(r)]],
    lines: (r) => [["Candle", candleOf(r), r.candle ? `On ${day(r.candle.date)}: ₹${inr(r.candle.low)} to ₹${inr(r.candle.high)}, ${n1(r.candle.width_pct)}% apart` : undefined], ["Level it came back to", r.held ? `${r.held.name}, ₹${inr(r.held.price)}` : "none within reach", r.held ? dipOf(r.held.gap_pct) : undefined],
      ["Fall from its high", `${n1(r.base.depth_pct)}%`, `From ₹${inr(r.base.level)} on ${day(r.base.start)}`], ["Back to the high, against the stop", r.reward == null ? "—" : `${n1(r.reward)} to 1`, r.old_high == null ? undefined : `The way up to ₹${inr(r.old_high)}, the highest of 60 sessions, for each rupee down to the stop`], ["RS Rating", String(r.rs ?? "—"), RS_TITLE]],
    columns: [
      { key: "candle", label: "Candle", title: "What the candle at the end of the pullback shows", sort: (r) => candleOf(r), cell: candleOf, tip: (r) => (r.candle ? `On ${day(r.candle.date)}, ${n1(r.candle.width_pct)}% from low to high` : ""), up: true },
      { key: "held", label: "Level", title: "The average or earlier high it came back to; point at it for the price", sort: (r) => r.held?.name ?? "zz", cell: heldAt, under: (r) => (r.held ? dipOf(r.held.gap_pct) : ""), tip: (r) => (r.held ? `₹${inr(r.held.price)}, ${dipOf(r.held.gap_pct)}` : "None within reach"), up: true },
      { key: "reward", label: "Room", title: "The way back to the old high for each rupee down to the stop", sort: (r) => r.reward ?? -1, cell: (r) => (r.reward == null ? "—" : `${n1(r.reward)}×`) }, rsColumn],
    editable: [
      { key: "min_rs", label: "RS Rating at least", unit: "of 99", main: true, whole: true }, { key: "min_pullback_pct", label: "Pullback at least", unit: "% from the high", main: true }, TRADED,
      { key: "near_support_pct", label: "Low within", unit: "% of a level" }, { key: "trigger_days", label: "Candle counts for", unit: "sessions", whole: true }, { key: "max_risk_pct", label: "Candle at most", unit: "% wide" }, { key: "min_reward", label: "Room back to the high at least", unit: "times the stop" }, PRICE],
    checkHeads: { leader: "The trend around it", pulled_back: "The pullback", candle: "The candle", deep_enough: "Beside the setup" },
    ruleHeads: { "A leader": "The trend around it", "A pullback": "The pullback", "Selling that is taken up": "The candle: either of two kinds", "The level": "The breakout" },
    idea: "Charles Harris waits for a strong stock to fall back, and acts near the low instead of at a new high. The question is whether the level holds. The screen looks for one candle that suggests it: a dip under the level that was taken back the same day, or a day so quiet that the selling seems to pause. That candle's high is the level, and its low is where the method gives up.",
    rules: (l) => [
      tradedAndPrice(l),
      ["A leader", `An RS Rating of ${l.min_rs} or more, the same figure as on the CANSLIM page. A stock listed for under a year has none, and that check is left out.`],
      ["In an uptrend", "Above its 50-day average, and that average is higher than 20 sessions ago."],
      ["A pullback", `${n1(l.min_pullback_pct, 0)}% or more from the high it began at. Once half of a fall is won back that pullback is over, and the next is read from the high after it. The method likes ${n1(l.deep_from, 0)} to ${n1(l.deep_to, 0)}% best; that is shown, not needed.`],
      ["At a level it held before", `The day's low comes within ${n1(l.near_support_pct, 0)}% of the 10- or 21-day exponential average, the 50-, 100- or 200-day average, or an earlier high it has closed above since. The day closes at or above that level.`],
      ["Selling that is taken up", `Demand tail: under the level and back, a lower tail ${n1(l.tail_body)} times the body or more, a close in the top third of the day. Gap-down reversal: a lower open, then a rise to a close in the top third. Upside reversal: under the low of the day before, then a close in the top third and above the day before.`],
      ["Or selling that pauses", `Inside day: a day within the range of the one before. Tight day: the narrowest of ${l.tight_days}, at most two thirds of an average one.`],
      ["Not too wide", `From its low to its high the candle is ${n1(l.max_risk_pct, 0)}% or less, because its low is the stop.`],
      ["The level", `The candle's high. The candle counts for ${l.trigger_days} sessions while its low holds, and the stock is Ready. The first close above the high is the breakout, shown for ${l.breakout_days} sessions. It fails at a close under the candle's low.`],
      ["Shown but not needed", `Little volume on the falling days, more than usual on a reversal and less on a quiet day, ${n1(l.min_reward)} times as much room up to the highest price of ${l.max_base} sessions as down to the stop, growing profit and sales, and where the Nifty 500 stands against its 21-day average.`],
      ["The score", "Up to 70 points for the checks passed and up to 30 for the sessions since the high, all of them at 30. It decides the order of the list. The past results below show how it did."]],
    test: "out as soon as the candle's low breaks (8% down at most) or at the first close under the 21-day average, or under the 50-day one when it was already below the 21-day.",
    note: "The table by RS Rating also counts breakouts of stocks that do not lead, which the screen leaves out. We also tested the method's own habit of acting at the candle's close, without waiting for a close above its high: 14% of those made money.", needed: 81 },

  blueprint: {
    name: "Blueprint swing", about: "A leader in the right part of its price cycle that rests at a key average, where one candle puts the stop close", course: true,
    hints: { READY: "A leader in the right phase, rested for two weeks or more, at a key average, and the last day is one of the three entry candles", BREAKOUT: "Closed above that candle's high in the last few sessions, and not under its low since", BUILDING: "A leader in the right phase resting at a key average, but without an entry candle on the last day, or with one whose stop would be too wide",
      RISING: "A leader in the right phase that has not rested for two weeks, fell too far, or is away from its averages", EXTENDED: "Closed above the candle in the last few sessions and is already far above it", FAILED: "Closed above the candle's high, then under its low", NONE: "In another phase of its cycle, or not a leader" },
    averages: [{ key: "ema10", name: "10-day" }, { key: "ema21", name: "21-day" }, { key: "sma50", name: "50-day" }], mini: 1, chart: "Outlined box: the entry candle.",
    level: "The high of the entry candle, or of the last day while there is none", stop: (l) => `The low of the entry candle, or ${n1(l.max_risk_pct, 0)}% down if that is nearer`, ownLimits: "price or traded value", table: "Every leader in the right phase",
    rise: "From the lowest low of the six months before the high",
    card: (r) => [["Candle", candleOf(r)], ["At", heldAt(r)]],
    lines: (r) => [["Entry candle", candleOf(r), r.candle ? `On ${day(r.candle.date)}: ₹${inr(r.candle.low)} to ₹${inr(r.candle.high)}, ${n1(r.candle.width_pct)}% apart` : undefined], ["Average it rests at", r.held ? `${r.held.name}, ₹${inr(r.held.price)}` : "none within reach", r.held ? dipOf(r.held.gap_pct) : undefined],
      ["Part of its cycle", partOf(r), "From the price, the 50-day and the 200-day average"], ["Depth of the rest", `${n1(r.base.depth_pct)}%`, `From ₹${inr(r.base.level)} on ${day(r.base.start)} to its low`],
      ["Twice the risk above the level", r.twice == null ? "—" : `₹${inr(r.twice)}`, "Where the method takes a third off and moves its stop up to the entry"], ["RS Rating", String(r.rs ?? "—"), RS_TITLE]],
    columns: [
      { key: "candle", label: "Candle", title: "Which of the three entry candles the last day is", sort: (r) => candleOf(r), cell: candleOf, tip: (r) => (r.candle ? `On ${day(r.candle.date)}, ${n1(r.candle.width_pct)}% from low to high; an average day moves ${n1(r.adr_pct)}%` : ""), up: true },
      { key: "held", label: "Average", title: "The key average it rests at; point at it for the price", sort: (r) => r.held?.name ?? "zz", cell: heldAt, under: (r) => (r.held ? dipOf(r.held.gap_pct) : ""), tip: (r) => (r.held ? `₹${inr(r.held.price)}, ${dipOf(r.held.gap_pct)}` : "None within reach"), up: true },
      { key: "cycle", label: "Phase", title: "The part of its price cycle: 1L is late phase 1, 2E is early phase 2", sort: (r) => r.cycle ?? "9", cell: (r) => r.cycle ?? "—", tip: partOf, up: true }, rsColumn],
    editable: [
      { key: "min_rs", label: "RS Rating at least", unit: "of 99", main: true, whole: true }, { ...REST, main: true }, TRADED, { key: "max_depth_pct", label: "Rest at most", unit: "% deep" }, { key: "fast_adr_pct", label: "10-day average counts from", unit: "% a day" },
      { key: "trigger_days", label: "Candle counts for", unit: "sessions", whole: true }, { key: "max_risk_pct", label: "Stop at most", unit: "% away" }, PRICE],
    checkHeads: { right_phase: "Its cycle and the leader", base_length: "The rest", candle: "The entry candle", rs_line: "More about it" },
    ruleHeads: { "The right part of the cycle": "Its cycle and the leader", "A rest": "The rest", "Trigger bar": "The entry candle: any one of these three", "A close stop": "The stop and the breakout" },
    idea: "The Blueprint course puts the place before the candle: the same candle means something in a leader that rests inside an uptrend, and nothing in a stock that is topping. So the screen first asks where a stock is in its cycle and whether it leads. Then it waits until the rest has come back to a key average, and looks for one candle that keeps the stop close.",
    rules: (l) => [
      tradedAndPrice(l),
      ["The right part of the cycle", `Phase 2: the price and the 50-day average are above a rising 200-day average. It is early when the 50-day average crossed over within ${l.early_sessions} sessions. Late phase 1: above a 200-day average that is not rising yet, and within ${n1(l.near_high_pct, 0)}% of the high of the year. Phases 1, 3 and 4 are left out. A stock too new for a 200-day average has to be above a rising 50-day one.`],
      ["A leader", `An RS Rating of ${l.min_rs} or more, the same figure as on the CANSLIM page. A stock listed for under a year has none, and that check is left out.`],
      ["A rest", `${l.min_base} sessions or more since the highest price of ${l.max_base} sessions, and ${n1(l.max_depth_pct, 0)}% deep at most.`],
      ["At a key average", `The 21-day exponential or the 50-day average. A stock that moves ${n1(l.fast_adr_pct, 0)}% a day or more may also rest at its 10-day exponential one. The day comes within half an average day of it and does not close further under it than that. The close is less than one average day above the 10-day average.`],
      ["Trigger bar", `Two thirds of an average day or less, and either the narrowest of ${l.tight_days} or inside the day before.`],
      ["Shakeout tail", "Goes under the lows of the week before, or under a key average, and closes in the top third of the day. The lower tail is half of the day or more."],
      ["Gap-down reversal", "Opens clearly under the close before and near the low of the day, and closes above its opening in the top 40% of the day."],
      ["A close stop", `From its high to its low the candle is one average day or less for a trigger bar, one and a half for the other two, and never more than ${n1(l.max_risk_pct, 0)}%.`],
      ["The level", `The candle's high. The candle counts ${l.trigger_days === 1 ? "on its own day only" : `for ${l.trigger_days} sessions while its low holds`}, and the stock is Ready. The first close above the high is the breakout, shown for ${l.breakout_days} sessions, unless that day opened more than ${n1(l.max_gap_pct)}% above it. It fails at a close under the candle's low.`],
      ["Shown but not needed", `Little volume on the candle, a close near its high, a stop closer still, a high of the year against the Nifty 500 during the rest, and a big gap up in the last ${l.gap_window} sessions that held.`],
      SCORE],
    test: "out as soon as the candle's low breaks (6% down at most) or at the first close under the 21-day average, or under the 50-day one when it was already below the 21-day.",
    note: "The tables by phase, RS Rating and opening also count breakouts the screen leaves out. We also tried the method's own orders, which act during the next day, take a third off at twice the risk and then move the stop up. On 24,564 cases the average was between −0.4% and +0.9%: on a third of them the day touched both the level and the stop, and daily prices cannot say which came first.", needed: 81 },
};

export const METHOD_NAME = Object.fromEntries(Object.entries(METHODS).map(([k, m]) => [k, m.name])) as Record<SetupId, string>;
export const hintOf = (setup: SetupId, s: SetupStatus | "NONE") => METHODS[setup].hints[s] ?? STATUS_INFO[s].hint;
