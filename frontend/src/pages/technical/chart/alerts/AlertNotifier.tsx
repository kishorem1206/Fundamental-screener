// Alert pop-ups and sound (W7), on every page: new alert events are read every 30 seconds; each shows a toast for
// 15 seconds (if the alert asked for a pop-up) and plays a short tone (if it asked for sound).
import { useEffect, useRef, useState } from "react";
import { alertEvents, type AlertEvent } from "../chartApi";

function beep() {
  try {
    const ac = new AudioContext(), o = ac.createOscillator(), g = ac.createGain();
    o.type = "sine"; o.frequency.value = 880; g.gain.value = 0.08;
    o.connect(g); g.connect(ac.destination); o.start(); o.stop(ac.currentTime + 0.25);
    window.setTimeout(() => ac.close(), 500);
  } catch { /* audio blocked until the user interacts with the page */ }
}

export function AlertNotifier() {
  const last = useRef<number | null>(null);
  const [toasts, setToasts] = useState<AlertEvent[]>([]);
  useEffect(() => {
    if (window.__EXPORT_BUNDLE__) return;
    let off = false;
    const poll = () => alertEvents(last.current ?? 0).then((r) => {
      if (off) return;
      const top = r.events.reduce((m, e) => Math.max(m, e.id), last.current ?? 0);
      if (last.current !== null) {                       // the first read only sets the starting point
        const fresh = r.events.filter((e) => e.id > (last.current ?? 0) && !e.seen);
        if (fresh.some((e) => e.delivery.sound !== false)) beep();
        const shown = fresh.filter((e) => e.delivery.popup !== false);
        if (shown.length) {
          setToasts((t) => [...shown, ...t].slice(0, 4));
          window.setTimeout(() => setToasts((t) => t.filter((x) => !shown.some((s) => s.id === x.id))), 15000);
        }
      }
      last.current = top;
    }).catch(() => {});
    poll();
    const timer = window.setInterval(poll, 30000);
    return () => { off = true; window.clearInterval(timer); };
  }, []);
  if (!toasts.length) return null;
  return (
    <div className="fixed bottom-4 right-4 z-[100] flex flex-col gap-2" role="status" aria-label="Alert notifications">
      {toasts.map((e) => (
        <div key={e.id} className="w-80 rounded-lg px-3 py-2 shadow-xl text-sm" style={{ background: "var(--bg-card)", border: "1px solid var(--accent-gold-bright)", color: "var(--text-primary)" }}>
          <div className="flex justify-between"><span className="eyebrow">Alert</span><button aria-label="Dismiss" onClick={() => setToasts((t) => t.filter((x) => x.id !== e.id))}>✕</button></div>
          <p>{e.text}</p>
        </div>
      ))}
    </div>
  );
}
