// R0: one range component for the 52-week range, valuation ranges and peer P25–P75.
// The parts are a track from lo to hi, an optional band, and a marker at the value. Display only.
export function RangeBar({ lo, hi, value, bandLo, bandHi, width = 140, loLabel, hiLabel, title }: {
  lo: number; hi: number; value: number | null | undefined;
  bandLo?: number | null; bandHi?: number | null;
  width?: number; loLabel?: string; hiLabel?: string; title?: string;
}) {
  const span = hi - lo;
  const at = (v: number) => (span > 0 ? Math.min(100, Math.max(0, ((v - lo) / span) * 100)) : 50);
  const band = bandLo != null && bandHi != null && span > 0 ? [at(Math.min(bandLo, bandHi)), at(Math.max(bandLo, bandHi))] : null;
  return (
    <div title={title} style={{ width }}>
      <div style={{ position: "relative", height: 6, borderRadius: 3, background: "var(--border-subtle)" }}>
        {band && <div style={{ position: "absolute", left: `${band[0]}%`, width: `${band[1] - band[0]}%`, top: 0, bottom: 0, borderRadius: 3,
                               background: "color-mix(in srgb, var(--accent-gold) 35%, transparent)" }} />}
        {value != null && Number.isFinite(value) && (
          <div aria-label="marker" style={{ position: "absolute", left: `calc(${at(value)}% - 1.5px)`, top: -3, width: 3, height: 12, borderRadius: 2,
                                            background: "var(--text-primary)" }} />
        )}
      </div>
      {(loLabel || hiLabel) && (
        <div className="num flex justify-between mt-1 text-[10.5px]" style={{ color: "var(--text-dim)" }}>
          <span>{loLabel}</span><span>{hiLabel}</span>
        </div>
      )}
    </div>
  );
}
