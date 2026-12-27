// The Daylight page's icons, copied path for path from daylight-reference.html. Menu icons: 24-unit box, 1.8 stroke.
// Tool icons: 20-unit box, 1.5 stroke.
import type { ReactNode } from "react";

const Nav = ({ children }: { children: ReactNode }) => (
  <svg width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>{children}</svg>
);
const Tool = ({ children, size = 20 }: { children: ReactNode; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden>{children}</svg>
);

export const NavIcon = {
  score: () => <Nav><path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z" /><path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" /><path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" /></Nav>,
  analysis: () => <Nav><rect width="7" height="7" x="3" y="3" rx="1" /><rect width="7" height="7" x="14" y="3" rx="1" /><rect width="7" height="7" x="14" y="14" rx="1" /><rect width="7" height="7" x="3" y="14" rx="1" /></Nav>,
  quick: () => <Nav><path d="M15.914 4a1.5 1.5 0 00-2.474-1.561l-9 9A1.5 1.5 0 005.5 14h4.002a.5.5 0 01.471.666L8.086 20a1.5 1.5 0 002.475 1.56l9-9A1.5 1.5 0 0018.5 10h-3.997a.5.5 0 01-.472-.667z" /></Nav>,
  canslim: () => <Nav><path d="M16 7h6v6" /><path d="m22 7-8.5 8.5-5-5L2 17" /></Nav>,
  stage: () => <Nav><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2" /></Nav>,
  trendline: () => <Nav><circle cx="19" cy="5" r="2" /><circle cx="5" cy="19" r="2" /><path d="M5 17A12 12 0 0 1 17 5" /></Nav>,
  technical: () => <Nav><path d="M9 5v4" /><rect width="4" height="6" x="7" y="9" rx="1" /><path d="M9 15v2" /><path d="M17 3v2" /><rect width="4" height="8" x="15" y="5" rx="1" /><path d="M17 13v3" /><path d="M3 3v16a2 2 0 0 0 2 2h16" /></Nav>,
  opportunities: () => <Nav><circle cx="12" cy="12" r="10" /><circle cx="12" cy="12" r="6" /><circle cx="12" cy="12" r="2" /></Nav>,
  setups: () => <Nav><path d="M2 5l4 14 4-12 3.5 8.5 3-5.5 2.5 3H22" /></Nav>,      // pullbacks that shrink
  ai: () => <Nav><path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z" /><path d="M20 2v4" /><path d="M22 4h-4" /><circle cx="4" cy="20" r="2" /></Nav>,
  portfolio: () => <Nav><path d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" /><rect width="20" height="14" x="2" y="6" rx="2" /></Nav>,
  markets: () => <Nav><circle cx="12" cy="12" r="10" /><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20" /><path d="M2 12h20" /></Nav>,
  daily: () => <Nav><rect x="3" y="4" width="18" height="17" rx="2" /><path d="M3 10h18M8 2v4M16 2v4M8 17v-3M12 17v-5M16 17v-2" /></Nav>,
  structure: () => <Nav><path d="M21 12c.552 0 1.005-.449.95-.998a10 10 0 0 0-8.953-8.951c-.55-.055-.998.398-.998.95v8a1 1 0 0 0 1 1z" /><path d="M21.21 15.89A10 10 0 1 1 8 2.83" /></Nav>,
  assumptions: () => <Nav><path d="M10 5H3" /><path d="M12 19H3" /><path d="M14 3v4" /><path d="M16 17v4" /><path d="M21 12h-9" /><path d="M21 19h-5" /><path d="M21 5h-7" /><path d="M8 10v4" /><path d="M8 12H3" /></Nav>,
  jobs: () => <Nav><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.5 2" /></Nav>,
  moon: () => <Nav><path d="M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401" /></Nav>,
  sun: () => <Nav><circle cx={12} cy={12} r={4} /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4" /></Nav>,
  search: () => <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="m21 21-4.34-4.34" /><circle cx="11" cy="11" r="8" /></svg>,
};

export const ToolIcon = {
  bell: () => <Tool><path d="M5 14V9a5 5 0 0 1 10 0v5l1.5 2h-13Z" /><path d="M8.5 17.5a1.6 1.6 0 0 0 3 0" /></Tool>,
  indicators: () => <Tool size={17}><circle cx="10" cy="10" r="2.5" /><path d="M10 2v2.5M10 15.5V18M2 10h2.5M15.5 10H18M4.3 4.3l1.8 1.8M13.9 13.9l1.8 1.8M4.3 15.7l1.8-1.8M13.9 6.1l1.8-1.8" /></Tool>,
  compare: () => <Tool size={17}><circle cx="10" cy="10" r="7" /><path d="M10 6v8M6 10h8" /></Tool>,
  alert: () => <Tool size={17}><circle cx="10" cy="11" r="6" /><path d="M10 8v3l2 1M4 4 6 2M16 4l-2-2" /></Tool>,
  undo: () => <Tool size={19}><path d="M7 6 3 10l4 4" /><path d="M3 10h9a5 5 0 0 1 0 10" /></Tool>,
  redo: () => <Tool size={19}><path d="m13 6 4 4-4 4" /><path d="M17 10H8a5 5 0 0 0 0 10" /></Tool>,
  full: () => <Tool size={19}><path d="M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4" /></Tool>,
  summary: () => <Tool size={18}><rect x="2.5" y="3" width="15" height="14" rx="2.5" /><path d="M12 3v14" /></Tool>,
  draw: () => <Tool size={18}><path d="M4 16l1-3.6L13.6 3.8a1.6 1.6 0 0 1 2.3 0l.3.3a1.6 1.6 0 0 1 0 2.3L7.6 15z" /></Tool>,
  camera: () => <Tool size={19}><rect x="2" y="6" width="16" height="11" rx="2" /><circle cx="10" cy="11.5" r="3" /><path d="M7 6l1.5-2h3L13 6" /></Tool>,
  calendar: () => <Tool size={18}><rect x="3" y="4" width="14" height="13" rx="1.5" /><path d="M3 8h14M7 2v4M13 2v4" /></Tool>,
  // the drawing bar
  cross: () => <Tool><path d="M10 2v6M10 12v6M2 10h6M12 10h6" /></Tool>,
  trend: () => <Tool><circle cx="4" cy="16" r="1.6" /><circle cx="16" cy="4" r="1.6" /><path d="M5.2 14.8 14.8 5.2" /></Tool>,
  channel: () => <Tool><path d="M2 14 14 4M6 18 18 8" /></Tool>,
  fib: () => <Tool><path d="M3 4h14M3 8h14M3 12h14M3 16h14" /><circle cx="3" cy="16" r="1.4" /><circle cx="17" cy="4" r="1.4" /></Tool>,
  shapes: () => <Tool><circle cx="7" cy="8" r="4" /><rect x="9" y="10" width="8" height="7" /></Tool>,
  brush: () => <Tool><path d="M3 17c3 0 4-2 4-4l7-9 2 2-9 7c-2 0-4 1-4 4Z" /></Tool>,
  arrow: () => <Tool><path d="M4 16 15 5M9 5h6v6" /></Tool>,
  text: () => <Tool><path d="M4 4h12M10 4v13" /></Tool>,
  patterns: () => <Tool><path d="M2 16l3-6 3 3 4-9 3 5 3-3" /></Tool>,
  measure: () => <Tool><path d="M3 14 14 3l3 3L6 17Z" /><path d="M7 10l1.5 1.5M10 7l1.5 1.5" /></Tool>,
  magnet: () => <Tool><path d="M5 3v7a5 5 0 0 0 10 0V3h-3v7a2 2 0 0 1-4 0V3Z" /><path d="M5 6h3M12 6h3" /></Tool>,
  trash: () => <Tool><path d="M4 6h12M8 6V4h4v2M6 6l1 11h6l1-11" /></Tool>,
};
