// What the Market Structure charts share: the axis, the box over a point, and the names of the lines with the pattern each is drawn in.
export const tip = { background: "var(--card)", border: "1px solid var(--border, var(--line))", borderRadius: 8, fontSize: 12.5, color: "var(--text)" };
export const axis = { fontSize: 11, fill: "var(--muted)" };

export const Swatch = ({ color, dash }: { color: string; dash?: string }) => <svg width={22} height={8} aria-hidden><line x1={1} x2={21} y1={4} y2={4} stroke={color} strokeWidth={2.2} strokeDasharray={dash} /></svg>;
export function LineKey({ lines }: { lines: { name: string; color: string; dash?: string }[] }) {
  return <div className="ms-key">{lines.map((l) => <span key={l.name}><Swatch color={l.color} dash={l.dash} />{l.name}</span>)}</div>;
}
