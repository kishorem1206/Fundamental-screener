const cache = new Map<string, Intl.NumberFormat>()
const nf = (o: Intl.NumberFormatOptions) => {
  const k = JSON.stringify(o)
  if (!cache.has(k)) cache.set(k, new Intl.NumberFormat('en-IN', o))
  return cache.get(k)!
}
export const DASH = '–'
type N = number | null | undefined
const minus = (s: string) => s.replace('-', '−')

export const num = (v: N, d = 2) =>
  v == null ? DASH : minus(nf({ minimumFractionDigits: d, maximumFractionDigits: d }).format(v))
/** With a sign, except when it rounds to zero. */
export const signed = (v: N, d = 2) => (v == null ? DASH : Math.abs(v) < 0.5 / 10 ** d ? num(0, d) : (v > 0 ? '+' : '') + num(v, d))
export const strike = (v: N) => (v == null ? DASH : nf({ maximumFractionDigits: 2 }).format(v))
export const pct = (v: N, d = 1) => (v == null ? DASH : num(v * 100, d) + '%')
export const signedPct = (v: N, d = 1) => (v == null ? DASH : signed(v * 100, d) + '%')
/** Rounded to the paisa first, so the same half rupee never shows as two different figures. */
export const rupees = (v: N, d = 0) => (v == null ? DASH : (v < 0 ? '−' : '') + '₹' + nf({ minimumFractionDigits: d, maximumFractionDigits: d }).format(Math.round(Math.abs(v) * 100) / 100))
/** Colour of a rupee figure as it is shown: a rounded zero is neither profit nor loss. */
export const tone = (v: number) => { const n = Math.round(v); return n > 0 ? 'up' : n < 0 ? 'dn' : undefined }
export const signedRupees = (v: number) => (v > 0 ? '+' : '') + rupees(v)
/** Small amounts keep a decimal, so a real but tiny exposure does not read as zero. */
export const exposure = (v: number) =>
  (v > 0 ? '+' : v < 0 ? '−' : '') + '₹' + nf({ maximumFractionDigits: Math.abs(v) < 10 ? 1 : 0 }).format(Math.abs(v))
/** Lakh / crore shorthand, e.g. 86.8L */
export const compact = (v: N) =>
  v == null ? DASH : v === 0 ? '0' : minus(nf({ notation: 'compact', maximumFractionDigits: 1 }).format(v).replace('T', 'K'))
export const signedCompact = (v: N) => (v != null && v > 0 ? '+' : '') + compact(v)

const IST = 'Asia/Kolkata'
const at = (iso: string) => new Date(iso.length === 10 ? iso + 'T00:00:00+05:30' : iso)
export const named = (iso: string, o: Intl.DateTimeFormatOptions) => at(iso).toLocaleDateString('en-IN', { timeZone: IST, ...o })
export const day = (iso: string) => named(iso, { day: 'numeric', month: 'short', year: 'numeric' })
export const shortDay = (iso: string) => named(iso, { day: 'numeric', month: 'short' })
export const weekday = (iso: string) => named(iso, { weekday: 'short', day: 'numeric', month: 'short' })
export const month = (iso: string) => named(iso, { month: 'short', year: '2-digit' })
export const clock = (iso: string) => at(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', second: '2-digit', timeZone: IST })
