/** Moving a whole strategy at once: every strike, the middle ones apart, or the gap to the outer ones. */
import type { Chain, Leg, Right } from './api'
import { draft } from './strategies'

export type Move = 'shift' | 'width' | 'hedge'
export interface Frame { width: number | null; hedge: number | null } // null when the trades have no such distance
const across = (v: number[]) => [...new Set(v)].sort((a, b) => a - b)

/** What each option leg does for one step: up, down or nothing. */
function steps(legs: Leg[], move: Move): Map<number, number> {
  const options = legs.filter(l => l.right !== 'FUT'), of = (r: Right) => across(options.filter(l => l.right === r).map(l => l.strike)), ce = of('CE'), pe = of('PE')
  const way = (l: Leg) => {
    if (move === 'shift') return 1
    if (move === 'width') return l.right === 'CE' ? 1 : -1 // each side moves whole, so the hedges keep their distance
    if (ce.length && pe.length) return l.right === 'CE' ? (ce.length > 1 && l.strike === ce.at(-1) ? 1 : 0) : pe.length > 1 && l.strike === pe[0] ? -1 : 0
    const k = ce.length ? ce : pe
    if (k.length > 2) return l.strike === k.at(-1) ? 1 : l.strike === k[0] ? -1 : 0
    return l.right === 'CE' ? (l.strike === k[1] ? 1 : 0) : l.strike === k[0] ? -1 : 0 // the further out-of-the-money one
  }
  return new Map(options.map(l => [l.id, way(l)]))
}

export function frameOf(legs: Leg[]): Frame {
  const options = legs.filter(l => l.right !== 'FUT')
  if (new Set(options.map(l => l.expiry)).size !== 1) return { width: null, hedge: null }
  const ce = across(options.filter(l => l.right === 'CE').map(l => l.strike)), pe = across(options.filter(l => l.right === 'PE').map(l => l.strike))
  const apart = ce.length && pe.length ? ce[0] - pe.at(-1)! : -1
  const up = (k: number[]) => (k.length > 1 ? [k.at(-1)! - k.at(-2)!] : []), down = (k: number[]) => (k.length > 1 ? [k[1] - k[0]] : [])
  const k = ce.length ? ce : pe, gaps = ce.length && pe.length ? [...up(ce), ...down(pe)] : k.length === 2 ? up(k) : [...up(k), ...down(k)]
  return { width: apart >= 0 ? apart : null, hedge: gaps.length ? Math.min(...gaps) : null }
}

/** The legs after one step, at today's prices, or null when a strike there has no price. Steps grow where strikes are further apart. */
export async function moved(legs: Leg[], move: Move, by: 1 | -1, gap: number, chainFor: (expiry: string) => Promise<Chain>): Promise<Leg[] | null> {
  const way = steps(legs, move), changed = legs.filter(l => way.get(l.id)), chains = new Map<string, Chain>(), frame = frameOf(legs)
  for (const e of new Set(changed.map(l => l.expiry))) chains.set(e, await chainFor(e))
  for (const times of [1, 2, 4, 5, 10]) {
    const size = times * gap
    if (by < 0 && ((move === 'hedge' && frame.hedge! - size <= 0) || (move === 'width' && frame.width! - 2 * size < 0))) return null
    const made = new Map(changed.map(l => {
      const at = l.strike + by * way.get(l.id)! * size, row = chains.get(l.expiry)!.rows.find(r => Math.abs(r.strike - at) < 1e-6)
      return [l.id, row ? draft(chains.get(l.expiry)!, row, l.right as Right, l.side) : null]
    }))
    if ([...made.values()].every(Boolean)) return legs.map(l => (made.has(l.id) ? { ...l, ...made.get(l.id)!, lots: l.lots } : l))
  }
  return null
}
