import type { Metrics, PeersData, ReportPrice } from "../../types/analysis";
import { fixed } from "../../shared/lib/display";
import { dayIST, instant } from "../../shared/lib/when";

const SHORT: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" };

/** What the report's price is: "NSE official close, 24 Dec 2026". A price that is not NSE's close says so. */
export function priceName(p: ReportPrice | null | undefined): string {
  if (p?.price == null) return "Price not available";
  const day = dayIST(p.session ?? p.as_of, SHORT);
  if (p.price_kind === "OFFICIAL_CLOSE") return `NSE official close, ${day}`;
  if (p.price_kind === "PRIOR_CLOSE") return `NSE official close, ${day}; ${dayIST(p.wanted_session, SHORT)} not on file`;
  return `${p.source ?? "Source not saved"}, ${day ?? "date not saved"}; not an official close`;
}

/** "−3.03%" from the close before, and null where the two closes are not comparable. */
export function priceMove(p: ReportPrice | null | undefined): string | null {
  return p?.change_pct == null ? null : `${p.change_pct >= 0 ? "+" : ""}${fixed(p.change_pct, 2)}%`;
}

/** The line under the price on the first page, short enough for two lines: "NSE close, 24 Dec 2026 · −3.03%". */
export function coverPrice(p: ReportPrice | null | undefined): string {
  return [priceName(p).replace("NSE official close", "NSE close"), priceMove(p)].filter(Boolean).join(" · ");
}

/** The day's last deal, only where it is another price than the close, with its own time. */
export function lastTrade(p: ReportPrice | null | undefined): string | null {
  const t = p?.last_trade;
  if (!t || p?.price_kind === "UNOFFICIAL" || Math.abs(t.price - p!.price) < 0.005) return null;
  const at = instant(t.at);
  return `Last trade ₹${fixed(t.price, 2)}${at ? `, ${dayIST(t.at, SHORT)}, ${at.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: true, timeZone: "Asia/Kolkata" })}` : ""}`;
}

const PE_SOURCE: Record<string, string> = { SCREENER: "Screener", NSE: "NSE" };

/** Where the P/E comes from and when it was read. It is never said to be worked out at the report's price. */
export function peName(m: Metrics | null | undefined): string {
  if (m?.pe_ratio == null) return m?.pe_note ?? "Not available";
  const from = m._metric_sources?.pe_ratio;
  const read = dayIST(m.pe_as_of ?? m.fetched_at, SHORT);
  return `${from && PE_SOURCE[from] ? `${PE_SOURCE[from]}\u2019s figure` : "Source not saved"}${read ? `, page read ${read}` : ""}`;
}

/** Who printed each P/E of the peer table. Screener's and NSE's are both on the last four quarters, but they are not one source. */
export function peSources(m: Metrics | null | undefined, peers: PeersData | null | undefined): string {
  const all = [{ name: "this company", from: m?.pe_ratio != null ? m._metric_sources?.pe_ratio : undefined, has: m?.pe_ratio != null },
    ...(peers?.peers ?? []).map((p) => ({ name: p.company_name || p.symbol, from: p.pe_source ?? undefined, has: p.pe_ratio != null }))].filter((x) => x.has);
  if (!all.length) return "No P/E is on file.";
  const plain = (n: string): string => n.replace(/\.$/, "");      // "Axis Bank Ltd." at the end of a sentence
  const by = (s: string | undefined): string[] => all.filter((x) => x.from === s).map((x) => plain(x.name));
  const screener = by("SCREENER"), nse = by("NSE"), other = all.filter((x) => x.from !== "SCREENER" && x.from !== "NSE").map((x) => plain(x.name));
  if (screener.length === all.length) return "P/E is the figure Screener prints, on the last four quarters, for every company.";
  const parts = [screener.length ? `Screener\u2019s for ${screener.join(", ")}` : null, nse.length ? `NSE\u2019s for ${nse.join(", ")}` : null,
    other.length ? `source not saved for ${other.join(", ")}` : null].filter(Boolean);
  return `P/E: ${parts.join("; ")}.${screener.length || nse.length ? " Screener\u2019s and NSE\u2019s are both on the last four quarters." : ""}`;
}

/** A report made while the market was open: its multiples were worked out, and scored, at the market value of that moment. */
export function multiplesNote(at: { market_cap: number; price: number | null; at: string | null } | null | undefined): string | null {
  return at ? `The multiples of this report were worked out at a market value of ₹${Math.round(at.market_cap / 1e7).toLocaleString("en-IN")} Cr${at.price != null ? `, at a price of ₹${fixed(at.price, 2)} when it was made` : ", from another count of the shares"}. The market cap on the first page is the official close × issued shares.` : null;
}
