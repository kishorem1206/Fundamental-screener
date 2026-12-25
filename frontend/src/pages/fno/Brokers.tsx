/** Broker settings on the F&O side: where prices come from now, the Kite login and the Dhan token. The cards are the Portfolio's own
    (pages/portfolio/pages/Brokers.tsx), so a key saved in one place is saved in both. */
import { BrokerMessage, KiteCard, TokenCard, useConnections } from '../portfolio/pages/Brokers'
import '../portfolio/pf.css'
import type { Status } from './api'
import { loginAddress } from './broker'
import { clock, day, num } from './format'
import { Card } from './ui'

type Row = { name: string; state: string; on: boolean; gives: string }
function sources(s: Status): Row[] {
  const kite = s.kite.streaming ? 'Live prices, every second' : s.kite.connected ? 'Live prices' : s.kite.account ? 'Logged in, but the key has no market-data plan' : s.kite.configured ? 'Not logged in today' : 'No keys saved'
  const dhan = s.dhan.connected ? 'Live prices' : s.dhan.problem ?? 'No token saved'
  const nse = s.nse.connected ? 'Live prices' : s.nse.problem ?? 'Starts at 9:15 am on a trading day'
  return [
    { name: 'Zerodha Kite', state: kite, on: s.kite.connected, gives: `Everything, to the second, with Zerodha’s paid plan. Positions, orders, funds and margin need only the login.${s.kite.connected && s.kite.feed_problem ? ` ${s.kite.feed_problem} Prices are asked for every few seconds instead.` : ''}` },
    { name: 'Dhan', state: dhan, on: s.dhan.connected, gives: 'The option chain, to the second. Needs Dhan’s Data API subscription.' },
    { name: 'NSE’s website', state: nse, on: s.nse.connected, gives: 'The option chain and futures of NIFTY, BANKNIFTY and every stock, as often as NSE updates its page. Free. Not SENSEX, which is on BSE.' },
    { name: 'Closing prices', state: s.closes.last ? `Stored up to ${day(s.closes.last)}` : 'Still being downloaded', on: !!s.closes.last, gives: 'From the exchanges’ daily files, whenever nothing above is live.' },
  ]
}

function Saved({ m }: { m: Status['minutes'] }) {
  if (!m.since) return <p className="note">Nothing is saved yet. A job of its own starts at 9:10 am on trading days, also when the app is closed. This Mac has to be on and awake.</p>
  return <><dl className="facts four"><div><dt>Since</dt><dd>{day(m.since)}</dd></div><div><dt>Last saved</dt><dd>{m.last ? `${day(m.last.slice(0, 10))}, ${clock(m.last)}` : '–'}</dd></div><div><dt>Trading days</dt><dd>{num(m.days, 0)}</dd></div><div><dt>On disk</dt><dd>{num(m.bytes / 1e6, 1)} MB</dd></div></dl>
    {m.large && <p className="error">The file has passed 1 GB, which is more than expected.</p>}
    <p className="note">Days older than a year are deleted by themselves. Minutes when this Mac was off or asleep are missing, because NSE keeps no past ones.</p></>
}

export default function BrokersPage({ status, onChange }: { status: Status | null; onChange: () => void }) {
  const { data, msg, busy, run, conn } = useConnections(null, onChange)
  const rows = status ? sources(status) : [], first = rows.find(r => r.on)
  return <main className="full">
    <Card title="Where prices come from" sub="The first live one in this order is used, for each name.">
      {!status ? <p className="empty">Loading…</p> : <ul className="sources">{rows.map((r, n) => <li key={r.name} aria-current={r === first || undefined}><b>{n + 1}. {r.name}</b>
        <span className={`tag ${r.on ? 'up' : ''}`}>{r.state}</span>{r === first && <span className="tag now">In use</span>}<p className="note">{r.gives}</p></li>)}</ul>}
    </Card>
    {status && <Card title="Prices saved within the day" sub="NIFTY and BANKNIFTY options from NSE, every minute. Charts within the day use them when Kite gives no prices.">
      <Saved m={status.minutes} /></Card>}
    <div className="dl-app"><div className="pf-root brokers">
      <BrokerMessage msg={msg} />
      {data && <KiteCard row={conn('KITE')} redirect={data.kite_redirect_url} busy={busy} run={run} login={loginAddress()} />}
      {data && <section className="pf-card p-6"><TokenCard only kind="DHAN" label="Dhan" row={conn('DHAN')} busy={busy} run={run}
        help="Dhan web → My Profile → Access DhanHQ APIs → generate an access token. F&O uses it for live option prices only. When it ends, paste a new one here. The Portfolio reads your Dhan holdings with the same token when you import them there." /></section>}
    </div></div>
    <p className="note foot">Keys and tokens are encrypted on the server and never sent back to the browser. The app only reads: it can’t place, change or cancel an order.</p>
  </main>
}
