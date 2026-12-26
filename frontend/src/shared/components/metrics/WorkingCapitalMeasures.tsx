import type { WorkingCapitalMeasures as Measures } from "../../../types/intelligence";

const cr = (v: number): string => `₹${Math.abs(Math.round(v)).toLocaleString("en-IN")} Cr`;
const days = (v: number | null | undefined): string => (v == null ? "—" : `${Math.round(v)} days`);
const NAMES: Record<string, string> = {
  other_liabilities: "customers' advances and other dues", short_loans: "short-term loans", other_assets: "other current assets", loans_given: "loans given", provisions: "provisions",
};
const OWED = new Set(["other_liabilities", "short_loans", "provisions"]);

/** Working capital days beside the cash conversion cycle, and why the two differ (user, 26 Dec 2026: 3 days against 126 for one company). */
export default function WorkingCapitalMeasures({ m, muted, text }: { m: Measures | null | undefined; muted: string; text: string }) {
  if (!m || m.working_capital_days == null || m.cash_conversion_cycle == null) return null;
  const lines = Object.entries(m.other ?? {}).filter((e): e is [string, number] => e[1] != null && Math.abs(e[1]) >= 1);
  const list = (owed: boolean) => lines.filter(([k]) => OWED.has(k) === owed).map(([k, v]) => `${NAMES[k] ?? k.replace(/_/g, " ")} ${cr(v)}`).join(", ");
  const owed = list(true), held = list(false);
  const p: React.CSSProperties = { fontSize: 11.5, color: muted, margin: "6px 0 0" };
  return (
    <div style={{ marginTop: 12 }}>
      <p style={{ ...p, color: text, fontWeight: 600 }}>Two measures, both right: {days(m.cash_conversion_cycle)} and {days(m.working_capital_days)}</p>
      <p style={p}>
        <b style={{ color: text }}>Cash conversion cycle, {days(m.cash_conversion_cycle)}:</b> how long money is tied up in trading. Customers pay after {days(m.receivable_days)}, {m.inventory_days != null ? `stock is held for ${days(m.inventory_days)}` : "stock days are not on file"}
        {m.payable_days != null ? <>, less the {days(m.payable_days)} suppliers wait</> : <> (suppliers' days not on file)</>}{m.payables_from && m.payables_from !== "Screener" ? `, from ${m.payables_from}` : ""}.
        {m.trade_amount != null ? ` That is ${cr(m.trade_amount)} at the year end.` : ""} This is the one to read for how fast the business turns stock into cash.
      </p>
      <p style={p}>
        <b style={{ color: text }}>Working capital days, {days(m.working_capital_days)}:</b> all current assets except cash and investments, less all current liabilities, in days of sales.
        {m.whole_amount != null ? ` That is ${m.whole_amount < 0 ? "minus " : ""}${cr(m.whole_amount)}.` : ""} It also counts items that are not trade{owed ? `: money owed (${owed})` : ""}{held ? `${owed ? " and" : ":"} money due in (${held})` : ""}.
      </p>
      {m.reading?.funded_by_others && <p style={p}><b style={{ color: text }}>So a low figure here is not fast collection:</b> {NAMES[m.reading.borrowed_from ?? ""] ?? "other dues"} pay for the {Math.round(m.reading.gap_days)} days between the two.</p>}
      <p style={p}>{m.payables_from && m.payables_from !== "Screener" ? "Screener's figures, with supplier days from the filing" : "Both are Screener's figures"}{m.period ? ` for the year to ${m.period}` : ""}. Never compare one company's cycle with another's working capital days.</p>
    </div>
  );
}
