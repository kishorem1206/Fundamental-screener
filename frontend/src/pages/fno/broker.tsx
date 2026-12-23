/** Where the broker logins are, for every page that needs one. They are kept in Portfolio, Broker settings, for the whole app. */
import type { Chain, Status } from './api'
import { day } from './format'

/** Zerodha's login, which comes back to the page it was opened from. */
const login = () => {
  const here = [...new URLSearchParams(location.search)].filter(([k]) => k === 'fno' || k.startsWith('fno_'))
  return `/api/portfolio/broker/kite/login?back=${encodeURIComponent(new URLSearchParams(here).toString())}`
}
export const LoginButton = ({ dark }: { dark?: boolean }) =>
  <a className={dark ? 'btn dark' : 'btn'} href={login()} onClick={e => { e.currentTarget.href = login() }} style={dark ? { marginTop: 14 } : undefined}>Log in to Kite</a>

/** Opens Portfolio at Broker settings (pages/portfolio/PortfolioApp.tsx reads the same key). */
export const SettingsButton = ({ dark }: { dark?: boolean }) =>
  <button className={dark ? 'btn dark' : 'btn'} style={dark ? { marginTop: 14 } : undefined} onClick={() => { try { localStorage.setItem('pf-page', 'brokers') } catch { /* private window */ } dispatchEvent(new CustomEvent('open-section', { detail: 'portfolio' })) }}>Broker settings</button>

/** A page that shows the Kite account, before a login. */
export const NeedsLogin = ({ configured, what }: { configured: boolean; what: string }) =>
  <div className="empty"><p>{configured ? `Log in to Kite to see your ${what} here.` : `Save your Kite keys in Broker settings, then log in here to see your ${what}.`}</p>{configured ? <LoginButton dark /> : <SettingsButton dark />}</div>

/** Why charts within the day are missing: they need Kite, with the plan that gives prices. */
export const whyDaily = (s: Status) => s.kite.account ? 'Your Kite key has no market-data plan, which charts within the day need.' : s.kite.configured ? 'Charts within the day need a Kite login, with a key that has Zerodha’s market-data plan.' : 'Charts within the day need Kite keys with Zerodha’s market-data plan.'

/** Says when the figures are not live, and what would make them so. */
export function Notice({ status, chain }: { status: Status | null; chain: Chain | null }) {
  if (!status || !chain || (chain.live && !chain.notes.length)) return null
  if (chain.live) return <div className="notice"><span>{chain.notes.join(' ')} Showing {chain.source} instead.</span></div>
  return <div className="notice"><span><b>Closing prices from {day(chain.captured_at)}, not live.</b> {status.dhan.problem ?? (status.dhan.connected ? 'Dhan’s live prices come back with the next answer.' : 'For live prices, save a Dhan token in Broker settings.')}</span>
    {!status.dhan.connected && <SettingsButton />}{status.kite.configured && !status.kite.account && <LoginButton />}</div>
}
