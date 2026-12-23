/** The lessons of the Learn page, keyed by the ids in PLANS. Trades come in the order PLANS lists them.
 * Formulas are per share and before charges; the page multiplies by the lot size. */
import type { Leg } from './api'
import { num, strike } from './format'

export type Trade = Pick<Leg, 'right' | 'side' | 'strike' | 'expiry' | 'lots' | 'lot_size' | 'entry'>
/** Points for one share, and how they were worked out when that takes a sum. `null` means there is no limit. */
export interface Sum { points: number | null; how?: string; note?: string }
export interface Even { at: number; how?: string }

export interface Lesson {
  also: string // its other common name
  idea: string
  view: string // when it suits
  trade: string[]
  breakeven: string; profit: string; loss: string // the rules in words
  evens?: (t: Trade[]) => Even[]; most?: (t: Trade[]) => Sum; least?: (t: Trade[]) => Sum // left out where no formula exists
  premium: string; margin: string; time: string; volatility: string
  good: string[]; bad: string[]
  brief: { view: string; premium: string; profit: string; loss: string; margin: string; time: string; volatility: string }
}

const sign = (t: Trade) => (t.side === 'BUY' ? 1 : -1)
/** What one share of the whole set costs. Minus means you receive it. */
export const netOf = (legs: Trade[]) => legs.reduce((a, t) => a + (t.right === 'FUT' ? 0 : sign(t) * t.lots * t.entry), 0)
const endValue = (t: Trade, price: number) => (t.right === 'FUT' ? price : Math.max(0, t.right === 'CE' ? price - t.strike : t.strike - price))
/** Profit or loss of one share at expiry, before charges. Only for trades that all end on the same day. */
export const atExpiry = (legs: Trade[], price: number) => legs.reduce((a, t) => a + sign(t) * t.lots * (endValue(t, price) - t.entry), 0)
export const sameDay = (legs: Trade[]) => legs.every(t => t.expiry === legs[0].expiry)
/** The most and the least one share can make at expiry, found from the trades and not from a formula. */
export function limits(legs: Trade[]) {
  const ends = [0, ...legs.filter(t => t.right !== 'FUT').map(t => t.strike)].map(p => atExpiry(legs, p)), rising = legs.reduce((a, t) => a + (t.right === 'PE' ? 0 : sign(t) * t.lots), 0)
  return { most: rising > 0 ? null : Math.max(...ends), least: rising < 0 ? null : Math.min(...ends) }
}
/** Whether a lesson's formulas hold for these trades. Uneven strikes can break them, and then only the figures are shown. */
export function holds(lesson: Lesson, legs: Trade[]) {
  if (!lesson.evens || !lesson.most || !lesson.least || !sameDay(legs)) return false
  const { most, least } = limits(legs), same = (a: number | null, b: number | null) => a === b || (a != null && b != null && Math.abs(a - b) < 0.011)
  const loss = lesson.least(legs).points
  return same(lesson.most(legs).points, most) && same(loss == null ? null : -loss, least) && lesson.evens(legs).every(e => Math.abs(atExpiry(legs, e.at)) < 0.011)
}

const k = strike, less = (v: number) => (v >= 0 ? `− ${num(v)}` : `+ ${num(-v)}`), plus = (v: number) => less(-v)
const net = netOf
const NO_LIMIT: Sum = { points: null }, ZERO = 'if the price went to zero'

export const LESSONS: Record<string, Lesson> = {
  long_calls: {
    also: 'Long call',
    idea: 'You pay a small price now for the right to gain if the price rises a lot.',
    view: 'You expect a big rise, and you expect it soon.',
    trade: ['Buy one CE. The strike is usually at the price now or a little above it.'],
    breakeven: 'Strike + premium paid', profit: 'No limit. Above break-even, every point the price rises is a point you gain.', loss: 'The premium you paid, and never more',
    evens: ([a]) => [{ at: a.strike + a.entry, how: `${k(a.strike)} + ${num(a.entry)}` }],
    most: () => NO_LIMIT, least: ([a]) => ({ points: a.entry }),
    premium: 'You pay it in full on the day you buy.', margin: 'None. The premium is all you need.',
    time: 'Works against you. The option loses a little value every day, and faster in the last days. A quick rise is what you need.',
    volatility: 'A rise in volatility makes the option worth more, so it helps you. After a big event such as results, volatility often falls and the option can lose value even if you were right about the direction.',
    good: ['The gain has no limit if the price rises a lot.', 'You know the most you can lose before you start.', 'No margin, so no calls for more money.'],
    bad: ['You lose the whole premium if the price ends at or below the strike.', 'Being right is not enough. The rise has to pass break-even before expiry.', 'Each quiet day costs you money.'],
    brief: { view: 'Big rise', premium: 'Pay', profit: 'No limit', loss: 'Premium paid', margin: 'None', time: 'Hurts', volatility: 'A rise helps' },
  },
  short_puts: {
    also: 'Short put',
    idea: 'You are paid a premium now, and you keep it if the price does not fall.',
    view: 'You expect the price to stay where it is or rise. It suits days when volatility is high, because the premium is bigger.',
    trade: ['Sell one PE. The strike is usually at the price now or a little below it.', 'If the price ends above the strike, the option is worth nothing and the premium is yours.'],
    breakeven: 'Strike − premium received', profit: 'The premium you received', loss: 'Very large. It grows with every point the price falls, and stops only because a price cannot go below zero. That is why some sites call it unlimited.',
    evens: ([a]) => [{ at: a.strike - a.entry, how: `${k(a.strike)} − ${num(a.entry)}` }],
    most: ([a]) => ({ points: a.entry }), least: ([a]) => ({ points: a.strike - a.entry, how: `${k(a.strike)} − ${num(a.entry)}`, note: ZERO }),
    premium: 'You receive it on the day you sell.', margin: 'Needed, and it is many times the premium. It rises if the price falls or volatility rises, and again on expiry day.',
    time: 'Works for you. The option you sold loses value each day, and you can buy it back for less.',
    volatility: 'A rise in volatility makes the option dearer to buy back, so it hurts you.',
    good: ['You gain if the price rises, stays still, or even falls a little.', 'Time is on your side.'],
    bad: ['One sharp fall can cost many times the premium you received.', 'It ties up a lot of money as margin, and you can be asked for more.', 'In a stock, if the PE ends in the money you must buy the shares at the strike price.'],
    brief: { view: 'Rise or flat', premium: 'Receive', profit: 'Premium received', loss: 'Very large', margin: 'Needed', time: 'Helps', volatility: 'A rise hurts' },
  },
  long_call_spread: {
    also: 'Bull call spread',
    idea: 'You buy a CE and sell a higher one to pay part of its price. You give up the gain above the higher strike.',
    view: 'You expect a small or medium rise.',
    trade: ['Buy one CE at or a little above the price now.', 'Sell one CE at a higher strike, for the same expiry.'],
    breakeven: 'Lower strike + net premium paid', profit: 'Higher strike − lower strike − net premium paid', loss: 'The net premium you paid',
    evens: l => [{ at: l[0].strike + net(l), how: `${k(l[0].strike)} ${plus(net(l))}` }],
    most: l => ({ points: l[1].strike - l[0].strike - net(l), how: `${k(l[1].strike)} − ${k(l[0].strike)} ${less(net(l))}` }), least: l => ({ points: net(l), how: `${num(l[0].entry)} − ${num(l[1].entry)}` }),
    premium: 'You pay. The CE you sell returns part of the cost of the one you buy.', margin: 'Needed because you sell an option, but small, because the CE you bought covers it.',
    time: 'Hurts, but less than with a single CE. The option you bought loses value and so does the one you sold, and the two partly cancel out. Once the price is near the higher strike, time starts to help.',
    volatility: 'Small effect. Both options gain or lose value together.',
    good: ['It costs less than buying the CE alone, and breaks even sooner.', 'The loss is limited to what you paid.', 'Its value moves up and down less from day to day.'],
    bad: ['The gain stops at the higher strike, however far the price rises.', 'You usually have to wait until near expiry to see the full profit.', 'It needs margin, and two orders instead of one.'],
    brief: { view: 'Small to medium rise', premium: 'Pay', profit: 'Gap between strikes − net premium', loss: 'Net premium paid', margin: 'Needed, small', time: 'Hurts a little', volatility: 'Small effect' },
  },
  short_put_spread: {
    also: 'Bull put spread',
    idea: 'You sell a PE for its premium and buy a lower one that limits your loss if the price falls.',
    view: 'You expect the price not to fall much. It can rise, stay still or slip a little.',
    trade: ['Sell one PE at or below the price now.', 'Buy one PE at a lower strike, for the same expiry. It is your protection.'],
    breakeven: 'Higher strike − net premium received', profit: 'The net premium you received', loss: 'Higher strike − lower strike − net premium received',
    evens: l => [{ at: l[1].strike + net(l), how: `${k(l[1].strike)} ${plus(net(l))}` }],
    most: l => ({ points: -net(l), how: `${num(l[1].entry)} − ${num(l[0].entry)}` }), least: l => ({ points: l[1].strike - l[0].strike + net(l), how: `${k(l[1].strike)} − ${k(l[0].strike)} ${plus(net(l))}` }),
    premium: 'You receive. The PE you sell brings in more than the one you buy costs.', margin: 'Needed, but much less than for selling a PE alone, because the loss is limited.',
    time: 'Helps while the price stays above the higher strike. The gain each day is smaller than with a single sold PE, because the option you bought loses value too.',
    volatility: 'Small effect. A rise hurts a little while the price is above both strikes.',
    good: ['You gain even if you are slightly wrong and the price slips a little.', 'The PE you bought stops the loss in a crash.', 'Time is on your side.'],
    bad: ['The most you can gain is small.', 'The most you can lose is often several times the most you can gain, so one loss can wipe out many wins.', 'It needs margin.'],
    brief: { view: 'Rise, flat or a small fall', premium: 'Receive', profit: 'Net premium received', loss: 'Gap between strikes − net premium', margin: 'Needed, small', time: 'Helps', volatility: 'Small effect' },
  },
  call_back_spread: {
    also: 'Call ratio back spread',
    idea: 'You sell one CE and use the money to buy two at a higher strike. A big rise pays without limit, and a fall costs little or nothing.',
    view: 'You expect a very strong rise. The worst result is a slow, small one.',
    trade: ['Sell one CE at or below the price now.', 'Buy two CE at a higher strike, for the same expiry.', 'Try to place it for a small credit or close to zero cost.'],
    breakeven: 'Upper: higher strike + gap between the strikes − net premium received. If you received premium there is also a lower one: lower strike + net premium received.', profit: 'No limit above the upper break-even', loss: 'Gap between the strikes − net premium received. It happens if the price ends exactly at the higher strike.',
    evens: l => { const [a, b] = l, n = net(l), up = { at: 2 * b.strike - a.strike + n, how: `${k(b.strike)} + ${k(b.strike - a.strike)} ${plus(n)}` }; return n < 0 ? [{ at: a.strike - n, how: `${k(a.strike)} + ${num(-n)}` }, up] : [up] },
    most: () => NO_LIMIT, least: l => ({ points: l[1].strike - l[0].strike + net(l), how: `${k(l[1].strike)} − ${k(l[0].strike)} ${plus(net(l))}` }),
    premium: 'You can pay, receive, or come out at zero. It depends on the strikes and the days left.', margin: 'Needed for the CE you sold. The two you bought cover it, so it is limited.',
    time: 'Hurts, most of all when the price sits near the higher strike in the last days. You own two options that lose value and have sold only one.',
    volatility: 'A rise helps, because you own more options than you sold.',
    good: ['The gain has no limit in a strong rise.', 'If you received premium, you keep that small amount when the price falls.', 'The loss is limited.'],
    bad: ['A small rise is the worst result. You can be right about the direction and still lose the most.', 'It needs a large move to pay.', 'Three options to buy and sell, so charges are higher.'],
    brief: { view: 'Very big rise', premium: 'Pay, receive or zero', profit: 'No limit', loss: 'Limited, worst at the higher strike', margin: 'Needed', time: 'Hurts', volatility: 'A rise helps' },
  },
  calendar_ce: {
    also: 'Long calendar with calls',
    idea: 'You sell a CE that ends soon and buy the same strike for a later expiry. The near one loses value faster, and that difference is your profit.',
    view: 'You expect the price to stay near the strike, or rise slowly to it, until the first expiry.',
    trade: ['Sell one CE of the near expiry.', 'Buy one CE of a later expiry at the same strike, usually at or a little above the price now.'],
    breakeven: 'There is no simple formula. It depends on what the later option will be worth on the day the near one ends. The figures here use today’s volatility.', profit: 'What the later CE is worth when the near one ends − net premium paid. It is highest if the price ends exactly at the strike.', loss: 'About the net premium you paid, if the price moves far away in either direction',
    premium: 'You pay, because the later option costs more.', margin: 'Needed for the CE you sold. On the day the near option ends, exchanges stop counting the later one as cover, so the margin can jump.',
    time: 'Helps while the price is near the strike, because the option you sold loses value faster than the one you bought.',
    volatility: 'A rise in the volatility of the later expiry helps you. A fall hurts, and it often comes right after a big event.',
    good: ['You can gain when the price hardly moves.', 'The loss is limited to about what you paid.', 'After the near option ends you still hold the later one, and can sell another against it.'],
    bad: ['A sharp move either way loses money, even a rise.', 'The gain is limited, and you cannot know it exactly in advance.', 'Once the near option has ended, what is left is a plain bought CE that loses value each day.'],
    brief: { view: 'Flat or a slow rise', premium: 'Pay', profit: 'Limited, highest at the strike', loss: 'About the net premium paid', margin: 'Needed', time: 'Helps near the strike', volatility: 'A rise helps' },
  },
  bull_condor: {
    also: 'Long call condor above the price',
    idea: 'Four CE at rising strikes. You pay little, and gain most if the price rises into the range between the two you sold.',
    view: 'You expect a rise, and you have a range in mind for where it will stop.',
    trade: ['Buy one CE a little above the price now.', 'Sell one CE higher, and another one higher still.', 'Buy one CE above those. The outer gaps must be the same width.'],
    breakeven: 'Lower: first strike + net premium paid. Upper: last strike − net premium paid.', profit: 'Second strike − first strike − net premium paid, if the price ends between the two sold strikes', loss: 'The net premium you paid, if the price ends below the first strike or above the last',
    evens: l => [{ at: l[0].strike + net(l), how: `${k(l[0].strike)} ${plus(net(l))}` }, { at: l[3].strike - net(l), how: `${k(l[3].strike)} ${less(net(l))}` }],
    most: l => ({ points: l[1].strike - l[0].strike - net(l), how: `${k(l[1].strike)} − ${k(l[0].strike)} ${less(net(l))}` }), least: l => ({ points: net(l), how: `${num(l[0].entry)} − ${num(l[1].entry)} − ${num(l[2].entry)} + ${num(l[3].entry)}` }),
    premium: 'You usually pay a small amount.', margin: 'Needed for the two you sold, but small, because the two you bought cover them.',
    time: 'Hurts while the price is below the first strike. Helps once it is between the two sold strikes.',
    volatility: 'Small effect overall.',
    good: ['A small cost for a gain that can be several times bigger.', 'The loss is limited on both sides.', 'You need only a range, not an exact price.'],
    bad: ['You lose if the price does not rise enough, and also if it rises too far.', 'The chance of the full profit is low.', 'Four trades, so charges and price gaps between buyers and sellers take a larger share.'],
    brief: { view: 'Rise into a range', premium: 'Usually pay', profit: 'First gap − net premium', loss: 'Net premium paid', margin: 'Needed, small', time: 'Helps in the range', volatility: 'Small effect' },
  },
  bull_butterfly: {
    also: 'Long call butterfly above the price',
    idea: 'You buy one CE, sell two higher and buy one higher still. It costs little and pays most at one price.',
    view: 'You expect a rise, and you have one target price in mind for expiry day.',
    trade: ['Buy one CE at or a little above the price now.', 'Sell two CE at your target price.', 'Buy one CE the same distance above the target.'],
    breakeven: 'Lower: first strike + net premium paid. Upper: last strike − net premium paid.', profit: 'Middle strike − first strike − net premium paid, if the price ends exactly at the middle strike', loss: 'The net premium you paid, if the price ends below the first strike or above the last',
    evens: l => [{ at: l[0].strike + net(l), how: `${k(l[0].strike)} ${plus(net(l))}` }, { at: l[2].strike - net(l), how: `${k(l[2].strike)} ${less(net(l))}` }],
    most: l => ({ points: l[1].strike - l[0].strike - net(l), how: `${k(l[1].strike)} − ${k(l[0].strike)} ${less(net(l))}` }), least: l => ({ points: net(l), how: `${num(l[0].entry)} − 2 × ${num(l[1].entry)} + ${num(l[2].entry)}` }),
    premium: 'You pay a small amount.', margin: 'Needed for the two you sold, but small, because the two you bought cover them.',
    time: 'Helps when the price is near the middle strike, most of all in the last days. Hurts when it is far away.',
    volatility: 'A rise hurts while the price is near the middle strike, because it makes a large move away more likely.',
    good: ['A small cost for a gain that can be several times bigger.', 'The loss is limited on both sides.', 'Cheaper than a condor with the same outer strikes.'],
    bad: ['The full profit needs one exact price, which almost never happens. Expect part of it at best.', 'You lose if the price does not rise, and also if it rises too far.', 'Four options to buy and sell, so charges take a larger share.'],
    brief: { view: 'Rise to a price', premium: 'Pay', profit: 'First gap − net premium', loss: 'Net premium paid', margin: 'Needed, small', time: 'Helps near the middle', volatility: 'A rise hurts near the middle' },
  },
  range_forward: {
    also: 'Bullish risk reversal',
    idea: 'You sell a PE below the price to pay for a CE above it. It costs almost nothing, gains without limit in a rise and loses heavily in a fall.',
    view: 'You expect a rise, and you are ready to hold through a fall as if you owned a future.',
    trade: ['Sell one PE below the price now.', 'Buy one CE above the price now, for the same expiry.'],
    breakeven: 'If you received premium: PE strike − net premium received. If you paid: CE strike + net premium paid.', profit: 'No limit above the CE strike', loss: 'Very large below the PE strike. It stops only because a price cannot go below zero.',
    evens: l => { const n = net(l); return [n <= 0 ? { at: l[0].strike + n, how: `${k(l[0].strike)} ${plus(n)}` } : { at: l[1].strike + n, how: `${k(l[1].strike)} + ${num(n)}` }] },
    most: () => NO_LIMIT, least: l => ({ points: l[0].strike + net(l), how: `${k(l[0].strike)} ${plus(net(l))}`, note: ZERO }),
    premium: 'Close to zero. You may pay or receive a little.', margin: 'Needed for the PE you sold, about the same as for selling a PE alone.',
    time: 'Small effect while the price is between the strikes, because one option was bought and one sold.',
    volatility: 'Small effect overall. A rise lifts both options.',
    good: ['You can gain from a big rise at almost no cost.', 'Between the two strikes you neither gain nor lose much, so there is room to be a little wrong.'],
    bad: ['A sharp fall costs as much as it would with a future.', 'It needs margin, and you can be asked for more in a fall.', 'In a stock, if the PE ends in the money you must buy the shares at the strike price.'],
    brief: { view: 'Rise, or no fall', premium: 'About zero', profit: 'No limit', loss: 'Very large', margin: 'Needed', time: 'Small effect', volatility: 'Small effect' },
  },
  long_future: {
    also: 'Long future',
    idea: 'You agree to buy at today’s price on a later date. Every point up is a gain and every point down is a loss, from the first point.',
    view: 'You expect a rise and want to gain from all of it.',
    trade: ['Buy one future. There is no strike and no premium.'],
    breakeven: 'The price you bought at', profit: 'No limit', loss: 'Very large. It grows with every point the price falls, and stops only because a price cannot go below zero.',
    evens: ([a]) => [{ at: a.entry }],
    most: () => NO_LIMIT, least: ([a]) => ({ points: a.entry, note: ZERO }),
    premium: 'None.', margin: 'Needed. Gains and losses are settled in cash every evening, so a fall takes money from your account the same day.',
    time: 'Almost none. The future usually trades a little above the price, and that small gap closes by expiry.',
    volatility: 'None directly, though the margin rises when prices swing more.',
    good: ['Simple. One point up is one point gained.', 'No loss of value with time, unlike a bought option.', 'Easy to buy and sell, with small gaps between buyers and sellers.'],
    bad: ['Losses start with the first point down and have no built-in stop.', 'You need cash ready for the daily losses.', 'You control a large amount with a small margin, so mistakes are magnified.'],
    brief: { view: 'Rise', premium: 'None', profit: 'No limit', loss: 'Very large', margin: 'Needed', time: 'Almost none', volatility: 'None' },
  },
  long_synthetic: {
    also: 'Synthetic long',
    idea: 'You buy a CE and sell a PE at the same strike. Together they gain and lose exactly like a future.',
    view: 'You expect a rise and want to gain from all of it, for an expiry that has no future of its own, such as a weekly one.',
    trade: ['Buy one CE at the price now.', 'Sell one PE at the same strike and expiry.'],
    breakeven: 'Strike + net premium paid', profit: 'No limit', loss: 'Very large. It grows with every point the price falls, and stops only because a price cannot go below zero.',
    evens: l => [{ at: l[0].strike + net(l), how: `${k(l[0].strike)} ${plus(net(l))}` }],
    most: () => NO_LIMIT, least: l => ({ points: l[0].strike + net(l), how: `${k(l[0].strike)} ${plus(net(l))}`, note: ZERO }),
    premium: 'Close to zero. The PE you sell pays for the CE you buy.', margin: 'Needed for the PE you sold, about the same as for a future.',
    time: 'Almost none. What the CE loses each day, the PE you sold gives back.',
    volatility: 'Almost none, for the same reason.',
    good: ['It works like a future for any expiry that has options.', 'No loss of value with time.', 'Almost no premium to pay.'],
    bad: ['Losses start with the first point down and have no built-in stop.', 'Two trades instead of one future, so charges are higher.', 'In a stock, one of the two will usually end in the money, and that is settled in shares.'],
    brief: { view: 'Rise', premium: 'About zero', profit: 'No limit', loss: 'Very large', margin: 'Needed', time: 'Almost none', volatility: 'Almost none' },
  },
}

export const WORDS: [string, string][] = [
  ['CE (call)', 'The right to buy at the strike price. It gains when the price rises.'],
  ['PE (put)', 'The right to sell at the strike price. It gains when the price falls.'],
  ['Strike', 'The price written into the option.'],
  ['Premium', 'The price of the option itself. The buyer pays it and the seller receives it.'],
  ['Expiry', 'The last day of the option. After that it is settled and gone.'],
  ['Lot', 'The number of shares in one contract. You trade in whole lots.'],
  ['In the money', 'The option would pay something if it ended now. Out of the money means it would pay nothing.'],
  ['Volatility (IV)', 'How much movement the option’s price allows for. When it rises, options cost more.'],
  ['Margin', 'Money your broker holds while you have a position that could lose more than you paid.'],
]
