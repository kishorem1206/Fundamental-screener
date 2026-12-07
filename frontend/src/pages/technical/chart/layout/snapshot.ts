// The chart snapshot (the camera button), laid out as TradingView's (user, 2026-12-07): a line naming who made it and
// when, the chart in a framed card with its legend (name, timeframe, O H L C, change, volume, every indicator with
// its values in its colours) drawn on it, and the app's badge underneath. The legend is copied from the one on the
// screen, text node by text node, so the image says exactly what the chart says; buttons and anything marked
// data-snap="skip" (live status, candle source, screener chips) are left out.
import type { ChartHandle } from "../engine/ChartView";
import { resolve } from "../engine/colors";

const PAD = 20, HEAD = 44, FOOT = 64;

function legendRuns(host: HTMLElement, origin: DOMRect) {
  const legend = host.querySelector<HTMLElement>('[aria-label="Legend"]');
  const out: { text: string; x: number; y: number; h: number; font: string; color: string }[] = [];
  if (!legend) return out;
  const walker = document.createTreeWalker(legend, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const el = n.parentElement;
    const text = (n.textContent ?? "").replace(/\s+/g, " ");      // spaces kept: "RSI" + " 14 close"
    if (!el || !text.trim() || el.closest('button, select, input, [data-snap="skip"]')) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none") continue;
    const r = document.createRange();
    r.selectNodeContents(n);
    // a wrapped text node has one box per line; each is drawn where it sits
    for (const box of Array.from(r.getClientRects())) {
      if (!box.width) continue;
      out.push({ text, x: box.left - origin.left, y: box.top - origin.top, h: box.height,
                 font: `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`, color: cs.color });
      break;
    }
  }
  return out;
}

function badge(g: CanvasRenderingContext2D, x: number, y: number, s: number, gold: string, text: string, display: string) {
  // the app's mark: a rounded square holding four small squares, then the name
  const r = 6 * s, w = 30 * s;
  g.save();
  g.strokeStyle = gold; g.lineWidth = 1.5 * s;
  g.beginPath(); g.roundRect(x, y, w, w, r); g.stroke();
  g.lineWidth = 1.6 * s;
  const q = 6 * s, o = 6.5 * s, gap = 2.5 * s;
  for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) g.strokeRect(x + o + dx * (q + gap), y + o + dy * (q + gap), q, q);
  g.fillStyle = text; g.font = `600 ${24 * s}px ${display}`; g.textBaseline = "middle";
  g.fillText("Kishore Stock Screener", x + w + 12 * s, y + w / 2 + 1 * s);
  g.restore();
}

export function snapshot(h: ChartHandle, symbol: string, tf: string, author: string) {
  const el = h.chart.chartElement();
  const shot = h.chart.takeScreenshot(true, false);
  const s = shot.width / Math.max(1, el.clientWidth);          // the screenshot is in device pixels
  // the element holding both the chart and its legend
  let host: HTMLElement | null = el;
  while (host && !host.querySelector('[aria-label="Legend"]')) host = host.parentElement;
  const runs = host ? legendRuns(host, el.getBoundingClientRect()) : [];

  const page = getComputedStyle(document.body);
  const root = getComputedStyle(document.documentElement);
  // theme colours resolved inside the page (the theme sets them below the root element)
  const v = (name: string, fb: string) => { const c = resolve(`var(${name}, ${fb})`); return c || fb; };
  const raw = (name: string, fb: string) => getComputedStyle(document.body).getPropertyValue(name).trim() || root.getPropertyValue(name).trim() || fb;
  const bg = v("--bg-base", "#0b1220"), text = v("--text-primary", page.color || "#e2e8f0");
  const card = v("--bg-card", bg), border = v("--border-subtle", "rgba(128,128,128,0.3)"), gold = v("--accent-gold", "#c9a227");
  const body = page.fontFamily || "Inter, sans-serif", display = raw("--font-display", "Georgia, serif");

  const W = shot.width + 2 * PAD * s, H = shot.height + (HEAD + FOOT) * s;
  const c = document.createElement("canvas");
  c.width = W; c.height = H;
  const g = c.getContext("2d");
  if (!g) return;
  g.fillStyle = bg; g.fillRect(0, 0, W, H);

  // who made it and when, as TradingView's top line
  const now = new Date();
  const stamp = now.toLocaleString("en-US", { timeZone: "Asia/Kolkata", month: "short", day: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
  g.fillStyle = text; g.font = `500 ${15 * s}px ${body}`; g.textBaseline = "middle";
  g.fillText(`${author ? `${author} created` : "Created"} with Kishore Stock Screener, ${stamp.replace(/, (\d\d:\d\d)$/, " $1")} UTC+5:30`, PAD * s, (HEAD / 2) * s);

  // the chart in its card
  const cx = PAD * s, cy = HEAD * s;
  g.fillStyle = card; g.fillRect(cx, cy, shot.width, shot.height);
  g.drawImage(shot, cx, cy);
  g.strokeStyle = border; g.lineWidth = 1 * s; g.strokeRect(cx - 0.5 * s, cy - 0.5 * s, shot.width + s, shot.height + s);

  // the legend, where it sits on the screen
  g.textBaseline = "middle";
  for (const r of runs) {
    if (r.x < 0 || r.y < 0 || r.x > el.clientWidth || r.y > el.clientHeight) continue;
    g.font = r.font.replace(/(\d+(\.\d+)?)px/, (_, px) => `${Number(px) * s}px`);
    g.fillStyle = r.color;
    g.fillText(r.text, cx + r.x * s, cy + (r.y + r.h / 2) * s);
  }

  // the badge, bottom left
  badge(g, PAD * s, cy + shot.height + (FOOT - 30) / 2 * s, s, gold, text, display);

  const a = document.createElement("a");
  a.href = c.toDataURL("image/png");
  const ist = new Date(now.getTime() + 5.5 * 3600e3).toISOString();
  a.download = `${symbol.replace(/^IDX:/, "").replace(/[^A-Za-z0-9]+/g, "_")}_${tf}_${ist.slice(0, 10)}_${ist.slice(11, 19).replace(/:/g, "-")}.png`;
  a.click();
}
