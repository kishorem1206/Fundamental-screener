/** What a page says and offers when it needs a broker. The keys are the whole app's: Brokers.tsx here, and Portfolio, Broker settings. */
import type { Chain, PastPrices, Status } from './api'
import { clock, day, shortDay } from './format'

/** Zerodha's login, which comes back to the page it was opened from. */
export const loginAddress = () => {
  const here = [...new URLSearchParams(location.search)].filter(([k]) => k === 'fno' || k.startsWith('fno_'))
  return `/api/portfolio/broker/kite/login?back=${encodeURIComponent(new URLSearchParams(here).toString())}`
}
export const LoginButton = ({ dark }: { dark?: boolean }) =>
  <a className={dark ? 'btn dark' : 'btn'} href={loginAddress()} onClick={e => { e.currentTarget.href = loginAddress() }} style={dark ? { marginTop: 14 } : undefined}>Log in to Kite</a>

/** Opens this side's Broker settings; FnoApp listens. */
export const SettingsButton = ({ dark }: { dark?: boolean }) =>
  <button className={dark ? 'btn dark' : 'btn'} style={dark ? { marginTop: 14 } : undefined} onClick={() => dispatchEvent(new CustomEvent('fno-page', { detail: 'brokers' }))}>Broker settings</button>

/** A page that shows the Kite account, before a login. */
export const NeedsLogin = ({ configured, what }: { configured: boolean; what: string }) =>
  <div className="empty"><p>{configured ? `Log in to Kite to see your ${what} here.` : `Save your Kite keys in Broker settings, then log in here to see your ${what}.`}</p>{configured ? <LoginButton dark /> : <SettingsButton dark />}</div>

const SAVED = ['NIFTY', 'BANKNIFTY'] // the names record.py saves
/** Why charts within the day are missing: they need Kite with the plan that gives prices, or saved minutes. */
export const whyDaily = (s: Status, symbol: string) => SAVED.includes(symbol) ? 'NSE’s prices are saved every minute on trading days, and charts within the day appear with the first ones.' : s.kite.account ? 'Your Kite key has no market-data plan, which charts within the day need.' : s.kite.configured ? 'Charts within the day need a Kite login, with a key that has Zerodha’s market-data plan.' : 'Charts within the day need Kite keys with Zerodha’s market-data plan.'

/** Since when prices within the day are there, and how new they are. */
export const savedSince = ({ minutes: m }: Status) => `Within the day: saved from NSE every minute since ${shortDay(m.since!)}.${m.last ? ` Last saved ${shortDay(m.last.slice(0, 10))}, ${clock(m.last)}.` : ''} Minutes when this Mac was off or asleep are missing.`
/** Where past prices of a set of trades come from. */
export function pastFrom(p: PastPrices) {
  if (p.every === 'day') return 'Closing prices, one point a day.'
  if (p.every !== 'saved') return 'Every 15 minutes, from Kite.'
  const since = shortDay(p.points.find(x => x.at.length > 10)!.at.slice(0, 10))
  return p.points[0].at.length > 10 ? `Every 15 minutes, saved from NSE since ${since}.` : `Closing prices, then every 15 minutes from ${since}, saved from NSE.`
}

/** Says when the figures are not live, and what would make them so. */
export function Notice({ status, chain }: { status: Status | null; chain: Chain | null }) {
  if (!status || !chain || (chain.live && !chain.notes.length)) return null
  if (chain.live) return <div className="notice"><span>{chain.notes.join(' ')} Showing {chain.source} instead.</span></div>
  // NSE gives live prices of its own names without a login, so a broker is offered only where one would help
  const bse = chain.symbol === 'SENSEX', dhan = status.dhan.problem
  const why = bse ? dhan ?? 'SENSEX options trade on BSE. Live prices need a Dhan token, or Kite with its market-data plan.' : status.nse.problem ? `${status.nse.problem} It is tried again every minute.` : 'Live prices start when the market opens at 9:15 am.'
  return <div className="notice"><span><b>Closing prices from {day(chain.captured_at)}, not live.</b> {why}</span>{(bse || status.nse.problem) && !status.dhan.connected && <SettingsButton />}</div>
}
