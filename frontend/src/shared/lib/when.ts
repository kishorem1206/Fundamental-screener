/** Dates and times of a report, always as read in India, whatever clock or time zone the reader's (or the printer's) computer has.
 *  The reader's own clock is never printed: a report opened a year later still says when it was made (FA-2026-000149 said 09:34 pm in one
 *  print and 02:00 pm in the next, 26 Dec 2026). */
const IST = "Asia/Kolkata";

const MONTHS = "JanFebMarAprMayJunJulAugSepOctNovDec";

/** A date alone ("2026-12-24") is that day in India, NSE's "24-Dec-2026 16:00:00" is a time in India, and anything else is an instant.
 *  Null when it cannot be read: no time is made up. */
export function instant(at: string | null | undefined): Date | null {
  if (!at) return null;
  const nse = /^(\d{2})-([A-Z][a-z]{2})-(\d{4})(?: (\d{2}:\d{2}(?::\d{2})?))?$/.exec(at);
  if (nse) at = `${nse[3]}-${String(MONTHS.indexOf(nse[2]) / 3 + 1).padStart(2, "0")}-${nse[1]}T${nse[4] ?? "00:00:00"}+05:30`;
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(at) ? `${at}T00:00:00+05:30` : at);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function dayIST(at: string | null | undefined, style: Intl.DateTimeFormatOptions = { day: "numeric", month: "long", year: "numeric" }): string | null {
  return instant(at)?.toLocaleDateString("en-IN", { ...style, timeZone: IST }) ?? null;
}

/** "26 December 2026, 09:34 pm IST (16:04 UTC)" */
export function timeIST(at: string | null | undefined): string | null {
  const d = instant(at);
  if (!d) return null;
  const clock = (timeZone: string, hour12: boolean): string => d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12, timeZone });
  return `${dayIST(at)}, ${clock(IST, true)} IST (${clock("UTC", false)} UTC)`;
}
