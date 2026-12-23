/** Strategy names and shapes, shared by the builder and the backtest. Keys are optopsy's names. */
import { memo } from 'react'
import type { Chain, Leg, LegRight, Right, Row, Side } from './api'

/** For use mid-sentence, keeping CE and PE in capitals. */
export const lower = (name: string) => name.toLowerCase().replace(/\b[cp]e\b/g, x => x.toUpperCase())

export type Draft = Omit<Leg, 'id'>
type Part = [right: LegRight, side: Side, moves: number, lots?: number, later?: true]
export type Outlook = 'bullish' | 'bearish' | 'neutral' | 'others'
interface Plan { name: string; view: string; kind: Outlook; legs: Part[]; untested?: true }

/** Strikes are placed in multiples of the expected move from the at-the-money strike. `later` is the next expiry.
 * Keys are optopsy's names where it can test the strategy; the others are marked untested. */
export const PLANS: Record<string, Plan> = {
  long_calls: { name: 'Buy CE', view: 'Rise', kind: 'bullish', legs: [['CE', 'BUY', 0]] },
  short_puts: { name: 'Sell PE', view: 'Rise or flat', kind: 'bullish', legs: [['PE', 'SELL', 0]] },
  long_call_spread: { name: 'Bull CE spread', view: 'Rise', kind: 'bullish', legs: [['CE', 'BUY', 0], ['CE', 'SELL', 0.75]] },
  short_put_spread: { name: 'Bull PE spread', view: 'Rise or flat', kind: 'bullish', legs: [['PE', 'BUY', -1], ['PE', 'SELL', -0.5]] },
  call_back_spread: { name: 'CE ratio back spread', view: 'Big rise', kind: 'bullish', legs: [['CE', 'SELL', 0], ['CE', 'BUY', 0.5, 2]] },
  calendar_ce: { name: 'Long calendar with CE', view: 'Slow rise', kind: 'bullish', untested: true, legs: [['CE', 'SELL', 0.25], ['CE', 'BUY', 0.25, 1, true]] },
  bull_condor: { name: 'Bull condor', view: 'Rise to a range', kind: 'bullish', untested: true, legs: [['CE', 'BUY', 0.25], ['CE', 'SELL', 0.75], ['CE', 'SELL', 1.25], ['CE', 'BUY', 1.75]] },
  bull_butterfly: { name: 'Bull butterfly', view: 'Rise to a price', kind: 'bullish', untested: true, legs: [['CE', 'BUY', 0], ['CE', 'SELL', 0.5, 2], ['CE', 'BUY', 1]] },
  range_forward: { name: 'Range forward', view: 'Rise, or no fall', kind: 'bullish', untested: true, legs: [['PE', 'SELL', -0.5], ['CE', 'BUY', 0.5]] },
  long_future: { name: 'Buy future', view: 'Rise', kind: 'bullish', untested: true, legs: [['FUT', 'BUY', 0]] },
  long_synthetic: { name: 'Long synthetic future', view: 'Rise', kind: 'bullish', untested: true, legs: [['CE', 'BUY', 0], ['PE', 'SELL', 0]] },

  long_puts: { name: 'Buy PE', view: 'Fall', kind: 'bearish', legs: [['PE', 'BUY', 0]] },
  short_calls: { name: 'Sell CE', view: 'Fall or flat', kind: 'bearish', legs: [['CE', 'SELL', 0]] },
  long_put_spread: { name: 'Bear PE spread', view: 'Fall', kind: 'bearish', legs: [['PE', 'BUY', 0], ['PE', 'SELL', -0.75]] },
  short_call_spread: { name: 'Bear CE spread', view: 'Fall or flat', kind: 'bearish', legs: [['CE', 'SELL', 0.5], ['CE', 'BUY', 1]] },
  put_back_spread: { name: 'PE ratio back spread', view: 'Big fall', kind: 'bearish', legs: [['PE', 'SELL', 0], ['PE', 'BUY', -0.5, 2]] },
  calendar_pe: { name: 'Long calendar with PE', view: 'Slow fall', kind: 'bearish', untested: true, legs: [['PE', 'SELL', -0.25], ['PE', 'BUY', -0.25, 1, true]] },
  bear_condor: { name: 'Bear condor', view: 'Fall to a range', kind: 'bearish', untested: true, legs: [['PE', 'BUY', -0.25], ['PE', 'SELL', -0.75], ['PE', 'SELL', -1.25], ['PE', 'BUY', -1.75]] },
  bear_butterfly: { name: 'Bear butterfly', view: 'Fall to a price', kind: 'bearish', untested: true, legs: [['PE', 'BUY', 0], ['PE', 'SELL', -0.5, 2], ['PE', 'BUY', -1]] },
  risk_reversal: { name: 'Risk reversal', view: 'Fall, or no rise', kind: 'bearish', untested: true, legs: [['PE', 'BUY', -0.5], ['CE', 'SELL', 0.5]] },
  short_future: { name: 'Sell future', view: 'Fall', kind: 'bearish', untested: true, legs: [['FUT', 'SELL', 0]] },
  short_synthetic: { name: 'Short synthetic future', view: 'Fall', kind: 'bearish', untested: true, legs: [['PE', 'BUY', 0], ['CE', 'SELL', 0]] },

  short_straddles: { name: 'Short straddle', view: 'Stays at a price', kind: 'neutral', legs: [['PE', 'SELL', 0], ['CE', 'SELL', 0]] },
  iron_butterfly: { name: 'Iron butterfly', view: 'Stays at a price', kind: 'neutral', legs: [['PE', 'BUY', -1], ['PE', 'SELL', 0], ['CE', 'SELL', 0], ['CE', 'BUY', 1]] },
  short_strangles: { name: 'Short strangle', view: 'Stays in range', kind: 'neutral', legs: [['PE', 'SELL', -1], ['CE', 'SELL', 1]] },
  iron_condor: { name: 'Iron condor', view: 'Stays in range', kind: 'neutral', legs: [['PE', 'BUY', -1.5], ['PE', 'SELL', -1], ['CE', 'SELL', 1], ['CE', 'BUY', 1.5]] },
  batman: { name: 'Batman', view: 'Moves a little', kind: 'neutral', untested: true, legs: [['PE', 'SELL', -1, 2], ['PE', 'BUY', -0.5], ['CE', 'BUY', 0.5], ['CE', 'SELL', 1, 2]] },
  double_plateau: { name: 'Double plateau', view: 'Moves a little', kind: 'neutral', untested: true, legs: [['PE', 'BUY', -1.75], ['PE', 'SELL', -1.25], ['PE', 'SELL', -0.75], ['PE', 'BUY', -0.25], ['CE', 'BUY', 0.25], ['CE', 'SELL', 0.75], ['CE', 'SELL', 1.25], ['CE', 'BUY', 1.75]] },
  jade_lizard: { name: 'Jade lizard', view: 'Flat, or a rise', kind: 'neutral', untested: true, legs: [['PE', 'SELL', -0.5], ['CE', 'SELL', 0.5], ['CE', 'BUY', 1]] },
  reverse_jade_lizard: { name: 'Reverse jade lizard', view: 'Flat, or a fall', kind: 'neutral', untested: true, legs: [['PE', 'BUY', -1], ['PE', 'SELL', -0.5], ['CE', 'SELL', 0.5]] },

  long_straddles: { name: 'Long straddle', view: 'Big move', kind: 'others', legs: [['CE', 'BUY', 0], ['PE', 'BUY', 0]] },
  long_strangles: { name: 'Long strangle', view: 'Big move', kind: 'others', legs: [['PE', 'BUY', -0.5], ['CE', 'BUY', 0.5]] },
  long_iron_butterfly: { name: 'Long iron butterfly', view: 'Big move', kind: 'others', untested: true, legs: [['PE', 'SELL', -1], ['PE', 'BUY', 0], ['CE', 'BUY', 0], ['CE', 'SELL', 1]] },
  reverse_iron_condor: { name: 'Long iron condor', view: 'Big move', kind: 'others', legs: [['PE', 'SELL', -1], ['PE', 'BUY', -0.5], ['CE', 'BUY', 0.5], ['CE', 'SELL', 1]] },
  ce_ratio_spread: { name: 'CE ratio spread', view: 'Small rise', kind: 'others', untested: true, legs: [['CE', 'BUY', 0], ['CE', 'SELL', 0.75, 2]] },
  pe_ratio_spread: { name: 'PE ratio spread', view: 'Small fall', kind: 'others', untested: true, legs: [['PE', 'BUY', 0], ['PE', 'SELL', -0.75, 2]] },
  strip: { name: 'Strip', view: 'Big move, more so a fall', kind: 'others', untested: true, legs: [['CE', 'BUY', 0], ['PE', 'BUY', 0, 2]] },
  strap: { name: 'Strap', view: 'Big move, more so a rise', kind: 'others', untested: true, legs: [['CE', 'BUY', 0, 2], ['PE', 'BUY', 0]] },
}

/** What an option is worth when the price still has a normal spread of `s` ahead of it, with everything in expected moves. */
function worth(right: LegRight, k: number, x: number, s: number) {
  if (right === 'FUT') return x
  const d = right === 'CE' ? x - k : k - x
  if (!s) return Math.max(d, 0)
  const z = d / s, t = 1 / (1 + 0.2316419 * Math.abs(z)), pdf = Math.exp(-z * z / 2) / Math.sqrt(2 * Math.PI)
  const tail = pdf * t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
  return d * (z > 0 ? 1 - tail : tail) + s * pdf
}
const REACH = 2.3
/** Profit or loss at the first expiry from low prices to high, in expected moves. */
function sketch(legs: Part[]) {
  const sign = (l: Part) => (l[1] === 'BUY' ? 1 : -1) * (l[3] ?? 1)
  const paid = legs.reduce((a, l) => a + sign(l) * worth(l[0], l[2], 0, l[4] ? Math.SQRT2 : 1), 0)
  return Array.from({ length: 93 }, (_, i) => { const x = -REACH + (2 * REACH * i) / 92; return [x, legs.reduce((a, l) => a + sign(l) * worth(l[0], l[2], x, l[4] ? 1 : 0), 0) - paid] as const })
}
/** The payoff at expiry as a small drawing, green where it makes money and red where it loses. */
export const Shape = memo(function Shape({ id, wide }: { id: string; wide?: boolean }) {
  const plan = PLANS[id]
  if (!plan) return null
  const w = wide ? 72 : 44, h = wide ? 38 : 22, points = sketch(plan.legs), top = Math.max(0.35, ...points.map(([, v]) => Math.abs(v)))
  const at = ([x, v]: readonly [number, number]) => `${(((x + REACH) / (2 * REACH)) * w).toFixed(1)} ${(h / 2 - (v / top) * (h / 2 - 2)).toFixed(1)}`
  const part = (up: boolean) => points.slice(1).map((p, i) => ((points[i][1] + p[1] >= 0) === up ? `M${at(points[i])}L${at(p)}` : '')).join('')
  return <svg width={w} height={h} aria-hidden fill="none" strokeLinecap="round"><path d={`M0 ${h / 2}H${w}`} stroke="var(--neutral)" strokeDasharray="2 3" />
    <path d={part(false)} stroke="var(--dn)" strokeWidth={2} /><path d={part(true)} stroke="var(--up)" strokeWidth={2} /></svg>
})

/** Buyers usually pay the ask and sellers receive the bid, so start there. */
export function draft(chain: Chain, row: Row, right: Right, side: Side): Draft | null {
  const v = right === 'CE' ? row.call : row.put
  if (!v || v.price == null) return null
  const quoted = v.price_basis === 'mid' ? (side === 'BUY' ? v.ask : v.bid) : null
  return {
    right, side, strike: row.strike, expiry: chain.expiry, lots: 1, lot_size: v.lot_size,
    entry: Math.round((quoted ?? v.price) * 100) / 100, iv: v.iv ?? row.call?.iv ?? row.put?.iv ?? chain.atm_iv,
  }
}

/** Legs of a ready-made strategy at today's prices. `next` is the chain of the following expiry, for calendars.
 * Distances are whole multiples of one step, so both sides of a butterfly or condor are equally wide.
 * A calendar needs one strike with a price in both expiries, near the one wanted. */
export function fromPlan(chain: Chain, plan: Part[], next: Chain | null): Draft[] | null {
  const move = chain.expected_move ?? chain.spot * 0.02, i = chain.rows.findIndex(r => r.strike === chain.atm_strike)
  const gap = Math.abs((chain.rows[i + 1] ?? chain.rows[i - 1])?.strike - chain.atm_strike) || chain.spot * 0.01, unit = Math.max(1, Math.round((move * 0.25) / gap)) * gap
  const legs = plan.map(([right, side, m, lots = 1, later]): Draft | null => {
    const c = later ? next : chain
    if (!c) return null
    if (right === 'FUT') {
      const lot = chain.rows.flatMap(r => r.call ?? r.put ?? [])[0]?.lot_size
      return c.future && lot ? { right, side, strike: 0, expiry: c.future.expiry, lots, lot_size: lot, entry: c.future.ltp, iv: null } : null
    }
    const target = chain.atm_strike + (m / 0.25) * unit
    const priced = (x: Chain | null) => x?.rows.filter(r => (right === 'CE' ? r.call : r.put)?.price != null) ?? []
    const pair = plan.some(p => p[0] === right && p[2] === m && !!p[4] !== !!later), other = pair && new Set(priced(later ? chain : next).map(r => r.strike))
    const row = priced(c).filter(r => !other || (other.has(r.strike) && Math.abs(r.strike - target) <= 3 * unit)).reduce<Row | null>((a, b) => (!a || Math.abs(b.strike - target) < Math.abs(a.strike - target) ? b : a), null)
    const d = row && draft(c, row, right, side)
    return d && { ...d, lots }
  })
  const strikes = new Set(legs.map(l => l && `${l.right}${l.strike}${l.expiry}`))
  return legs.every(Boolean) && strikes.size === legs.length ? (legs as Draft[]) : null
}
