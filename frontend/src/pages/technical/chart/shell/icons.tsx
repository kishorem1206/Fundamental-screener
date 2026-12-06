// Line icons for the chart shell, drawn for this app (no third-party icon art). 20×20, currentColor.
const P = { fill: "none", stroke: "currentColor", strokeWidth: 1.5, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
const S = ({ children, title }: { children: React.ReactNode; title?: string }) => (
  <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden={title ? undefined : true} role={title ? "img" : undefined}>{title && <title>{title}</title>}{children}</svg>
);

export const Icon = {
  cross: () => <S><path {...P} d="M10 2v6M10 12v6M2 10h6M12 10h6" /></S>,
  trend: () => <S><circle {...P} cx="4" cy="16" r="1.6" /><circle {...P} cx="16" cy="4" r="1.6" /><path {...P} d="M5.2 14.8 14.8 5.2" /></S>,
  ray: () => <S><circle {...P} cx="4" cy="16" r="1.6" /><path {...P} d="M5.2 14.8 18 2" /></S>,
  hline: () => <S><path {...P} d="M2 10h16" /><circle {...P} cx="10" cy="10" r="1.6" /></S>,
  vline: () => <S><path {...P} d="M10 2v16" /><circle {...P} cx="10" cy="10" r="1.6" /></S>,
  fib: () => <S><path {...P} d="M3 4h14M3 8h14M3 12h14M3 16h14" /><circle {...P} cx="3" cy="16" r="1.4" /><circle {...P} cx="17" cy="4" r="1.4" /></S>,
  channel: () => <S><path {...P} d="M2 14 14 4M6 18 18 8" /></S>,
  rect: () => <S><rect {...P} x="3" y="5" width="14" height="10" rx="1" /></S>,
  arrow: () => <S><path {...P} d="M4 16 15 5M9 5h6v6" /></S>,
  brush: () => <S><path {...P} d="M3 17c3 0 4-2 4-4l7-9 2 2-9 7c-2 0-4 1-4 4Z" /></S>,
  text: () => <S><path {...P} d="M4 4h12M10 4v13" /></S>,
  measure: () => <S><path {...P} d="M3 14 14 3l3 3L6 17Z" /><path {...P} d="M7 10l1.5 1.5M10 7l1.5 1.5" /></S>,
  reg: () => <S><path {...P} d="M2 15 18 5M2 11 18 1M2 19 18 9" opacity="0.8" /></S>,
  plus: () => <S><circle {...P} cx="10" cy="10" r="7" /><path {...P} d="M10 6v8M6 10h8" /></S>,
  indicators: () => <S><path {...P} d="M2 16h16" /><path {...P} d="M3 13l4-5 3 3 4-6 3 4" /></S>,
  alert: () => <S><circle {...P} cx="10" cy="11" r="6" /><path {...P} d="M10 8v3l2 1M4 4 6 2M16 4l-2-2" /></S>,
  replay: () => <S><path {...P} d="M9 5 4 10l5 5M16 5l-5 5 5 5" /></S>,
  undo: () => <S><path {...P} d="M7 6 3 10l4 4" /><path {...P} d="M3 10h9a5 5 0 0 1 0 10" /></S>,
  redo: () => <S><path {...P} d="m13 6 4 4-4 4" /><path {...P} d="M17 10H8a5 5 0 0 0 0 10" /></S>,
  layout: () => <S><rect {...P} x="3" y="3" width="6" height="6" /><rect {...P} x="11" y="3" width="6" height="6" /><rect {...P} x="3" y="11" width="6" height="6" /><rect {...P} x="11" y="11" width="6" height="6" /></S>,
  search: () => <S><circle {...P} cx="9" cy="9" r="5" /><path {...P} d="m13 13 4 4" /></S>,
  settings: () => <S><circle {...P} cx="10" cy="10" r="2.5" /><path {...P} d="M10 2v2.5M10 15.5V18M2 10h2.5M15.5 10H18M4.3 4.3l1.8 1.8M13.9 13.9l1.8 1.8M4.3 15.7l1.8-1.8M13.9 6.1l1.8-1.8" /></S>,
  full: () => <S><path {...P} d="M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4" /></S>,
  camera: () => <S><rect {...P} x="2" y="6" width="16" height="11" rx="2" /><circle {...P} cx="10" cy="11.5" r="3" /><path {...P} d="M7 6l1.5-2h3L13 6" /></S>,
  timeframes: () => <S><rect {...P} x="3" y="3" width="14" height="14" rx="2" /><path {...P} d="M3 8h14M3 13h14M8 3v14" /></S>,
  sector: () => <S><path {...P} d="M10 2v8h8a8 8 0 1 1-8-8Z" /><path {...P} d="M13 2a5 5 0 0 1 5 5h-5Z" /></S>,
  patterns: () => <S><path {...P} d="M2 15l4-8 4 6 4-10 4 8" /><circle {...P} cx="14" cy="3" r="1.3" /></S>,
  help: () => <S><circle {...P} cx="10" cy="10" r="8" /><path {...P} d="M7.8 7.6a2.3 2.3 0 1 1 3.2 2.2c-.6.3-1 .8-1 1.5v.5M10 14.5v.1" /></S>,
  calendar: () => <S><rect {...P} x="3" y="4" width="14" height="13" rx="1.5" /><path {...P} d="M3 8h14M7 2v4M13 2v4" /></S>,
  chevron: () => <S><path {...P} d="m12 5-5 5 5 5" /></S>,
  close: () => <S><path {...P} d="m5 5 10 10M15 5 5 15" /></S>,
  eye: () => <S><path {...P} d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5Z" /><circle {...P} cx="10" cy="10" r="2" /></S>,
  eyeOff: () => <S><path {...P} d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5Z" /><path {...P} d="M3 17 17 3" /></S>,
};
