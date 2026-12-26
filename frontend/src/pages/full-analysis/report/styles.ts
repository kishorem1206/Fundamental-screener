/** The report's stylesheet: one publication, on screen and on paper. Tokens first, then the parts, then what only print needs.
 *  Presentation only. Colours are those of design.ts; a colour is written here once, as a variable on the report's root. */
import serif from "../../../assets/fonts/source-serif-4-latin.woff2?inline";
import serifItalic from "../../../assets/fonts/source-serif-4-italic-latin.woff2?inline";
import sans from "../../../assets/fonts/inter-latin.woff2?inline";
import sansExt from "../../../assets/fonts/inter-latin-ext.woff2?inline";
import { P, PT } from "./design";

const cssText = (s: string): string => `"${s.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/[\n<]/g, " ")}"`;

/** The cover title gets smaller as the name gets longer, so that the cover stays one page. */
export const nameClass = (name?: string | null): string | undefined => {
  const n = (name || "").length;
  return n > 80 ? "er-long-name er-longest-name" : n > 48 ? "er-long-name er-longer-name" : n > 24 ? "er-long-name" : undefined;
};

/** The line at the head and foot of every printed page. Its words are the report's own: the company's name, the cover's line, the old footer. */
export const pageFurniture = (company: string): string => {
  const alone = company.length > 52;      // too long to share the line: the name stands there alone, on one line
  return `
@media print{
@page{size:A4;margin:21mm 0 17mm;background:${P.paper};
@top-left{content:${cssText(company)};font:600 ${alone ? 8 : 9.5}pt "Source Serif 4",Georgia,serif;white-space:nowrap;color:${P.green};margin:0 ${alone ? PT.side : 0}mm 6mm ${PT.side}mm;padding-bottom:2mm;border-bottom:.6pt solid ${P.lineStrong};vertical-align:bottom}
@top-right{content:${alone ? "none" : '"Institutional research · editorial edition"'};font:600 8pt Inter,sans-serif;letter-spacing:.07em;text-transform:uppercase;color:${P.goldInk};margin:0 ${PT.side}mm 6mm 0;padding-bottom:2.2mm;border-bottom:.6pt solid ${P.lineStrong};vertical-align:bottom}
@bottom-left{content:"Kishore Stock Screener · Editorial report";font:400 8pt Inter,sans-serif;color:${P.faint};margin:4.5mm 0 0 ${PT.side}mm;padding-top:2mm;border-top:.6pt solid ${P.lineStrong};vertical-align:top}
@bottom-right{content:counter(page) " / " counter(pages);font:600 8pt Inter,sans-serif;color:${P.faint};margin:4.5mm ${PT.side}mm 0 0;padding-top:2mm;border-top:.6pt solid ${P.lineStrong};vertical-align:top}
}
@page :first{margin-top:0;@top-left{content:none;border:0}@top-right{content:none;border:0}}
}`;
};

export const EDITORIAL_CSS = `
/* the fonts travel with the report (SIL Open Font License): from the web they sometimes came too late for the PDF, or not at all offline */
@font-face{font-family:"Source Serif 4";font-weight:400 600;font-style:normal;font-display:block;src:url(${serif}) format("woff2")}
@font-face{font-family:"Source Serif 4";font-weight:400 600;font-style:italic;font-display:block;src:url(${serifItalic}) format("woff2")}
@font-face{font-family:Inter;font-weight:400 700;font-style:normal;font-display:block;src:url(${sansExt}) format("woff2");unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:Inter;font-weight:400 700;font-style:normal;font-display:block;src:url(${sans}) format("woff2");unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}

/* ── tokens ── */
.er-root{--er-ink:${P.ink};--er-muted:${P.grey};--er-faint:${P.faint};--er-paper:${P.paper};--er-card:${P.plate};--er-soft:${P.head};--er-line:${P.line};--er-deep:${P.green};--er-deep-2:${P.green2};
--er-gold:${P.gold};--er-gold-soft:${P.goldSoft};--er-gold-ink:${P.goldInk};--er-good:${P.good};--er-watch:${P.watch};--er-risk:${P.risk};--er-slate:${P.slate};--er-sage:${P.sage};--er-sage-soft:${P.sageSoft};
--er-line-strong:${P.lineStrong};--er-serif:"Source Serif 4",Inter,Georgia,"Times New Roman",serif;--er-radius:6px;background:var(--er-paper);color:var(--er-ink);font:14px/1.55 Inter,ui-sans-serif,system-ui,sans-serif;font-variant-numeric:tabular-nums}
/* the app's shared charts read the app's variables; inside the report they get the report's colours */
.er-root{--text-primary:var(--er-ink);--text-secondary:var(--er-muted);--text-dim:var(--er-muted);--bg-card:var(--er-card);--bg-base:var(--er-paper);--bg-input:var(--er-soft);--border-subtle:var(--er-line);--accent:var(--er-gold);--font-display:var(--er-serif)}
.er-root h1,.er-root h2,.er-root h3,.er-root h4{font-family:var(--er-serif);font-weight:600;letter-spacing:-.008em;margin:0;color:var(--er-deep)}
.er-root h1{font-size:clamp(32px,4vw,58px);line-height:1.04}
.er-root h2{font-size:28px;line-height:1.18}
.er-root h3{font-size:18px;line-height:1.25}
.er-root h4{font-size:14px!important}
.er-root p,.er-root ul{margin:0}
.er-root a{color:inherit}
.er-right{text-align:right}
.er-muted{color:var(--er-muted)}
.er-down{color:var(--er-risk)!important}

/* ── tables: a warm head, thin rules between rows, no upright lines, figures to the right ── */
.er-root table{width:100%;border-collapse:collapse;font-size:12.5px}
.er-root th{text-align:left;color:var(--er-deep);font-size:10px!important;text-transform:uppercase;letter-spacing:.06em;font-weight:600;line-height:1.3;padding:8px 9px;background:var(--er-soft);border-top:1.5px solid var(--er-deep);border-bottom:1px solid var(--er-line);vertical-align:bottom}
.er-root td{padding:9px;border-bottom:1px solid var(--er-line);vertical-align:top}
.er-root tbody>tr:last-child>td{border-bottom:1px solid ${P.lineStrong}}
.er-root td:first-child{font-weight:600;color:var(--er-ink)}
.er-root th.er-right{text-align:right}
.er-root .er-row-poor td:first-child,.er-root .er-row-subject td:first-child{position:relative}
.er-root .er-row-poor td:first-child:before,.er-root .er-row-subject td:first-child:before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--er-risk)}
.er-root .er-row-subject td{background:var(--er-sage-soft);font-weight:700;color:var(--er-deep)}
.er-root .er-row-subject td:first-child:before{background:var(--er-deep)}
.er-quote{font-family:var(--er-serif);font-style:italic;font-size:1.08em;line-height:1.42}

/* ── screen frame ── */
.er-shell{display:grid;grid-template-columns:245px minmax(0,1fr);min-height:100vh}
.er-rail{position:sticky;top:0;height:100vh;padding:32px 22px;background:var(--er-deep);color:#F4F0E4;display:flex;flex-direction:column;overflow-y:auto}
.er-mark{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:.12em;font-size:11px;text-transform:uppercase}
.er-mark-icon{width:28px;height:28px;border-radius:5px;background:var(--er-gold);display:grid;place-items:center;color:#fff;font:600 16px var(--er-serif)}
.er-rail-title{margin:38px 0 6px;color:#fff;font:600 22px/1.15 var(--er-serif)}
.er-rail small{color:#AFC3BA;font-size:11px}
.er-toc{display:grid;gap:4px;margin-top:30px}
.er-toc a{padding:8px 10px;border-radius:5px;color:#BCCDC5;text-decoration:none;font-size:12px}
.er-toc a:hover{background:rgba(255,255,255,.08);color:#fff}
.er-rail-foot{margin-top:auto;border-top:1px solid rgba(255,255,255,.14);padding-top:18px;color:#A9BBB3;font-size:11px}
.er-main{max-width:1240px;width:100%;padding:26px 40px 70px}
.er-topbar{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:26px;color:var(--er-muted);font-size:11px;text-transform:uppercase;letter-spacing:.12em}
.er-topbar-actions{display:flex;gap:8px;align-items:center}
.er-button{border:1px solid var(--er-line);background:var(--er-card);color:var(--er-deep);border-radius:5px;padding:8px 13px;font:600 11px inherit;letter-spacing:.04em;cursor:pointer}

/* ── labels: where a figure comes from ── */
.er-prov{display:inline-block;font:600 8.5px/1.3 Inter,ui-sans-serif,system-ui,sans-serif;letter-spacing:.07em;text-transform:uppercase;white-space:nowrap}
.er-prov:before{content:"";display:inline-block;width:5px;height:5px;margin-right:4px;background:currentColor;transform:rotate(45deg) scale(.8);vertical-align:.08em}
.er-prov-reported{color:${P.good}}.er-prov-calculated{color:${P.slate}}.er-prov-benchmark{color:${P.goldInk}}.er-prov-ai{color:${P.ai}}.er-prov-third_party{color:${P.third}}.er-prov-unavailable{color:${P.faint}}
.er-root td .er-prov{font-size:7.5px;letter-spacing:.04em;opacity:.9}
.er-root td .er-prov:before{display:none}
.er-mark-letter{font-size:.68em;font-weight:700;line-height:0;margin-left:3px}
.er-legend{font-size:11.5px;color:var(--er-muted);margin-top:12px!important}.er-legend span+span{margin-left:14px}
.er-status{font-size:11px;font-weight:600;white-space:nowrap;letter-spacing:.02em}
.er-status-good{color:var(--er-good)}.er-status-watch{color:var(--er-watch)}.er-status-risk{color:var(--er-risk)}.er-status-info{color:var(--er-slate)}.er-status-none{color:var(--er-faint)}
.er-tag{font-size:10.5px;font-weight:600;letter-spacing:.05em}
.er-tag-good{color:var(--er-good)}.er-tag-watch{color:var(--er-watch)}.er-tag-risk{color:var(--er-risk)}.er-tag-info{color:var(--er-slate)}
.er-eyebrow{text-transform:uppercase;letter-spacing:.15em;font-size:10.5px;font-weight:600;color:var(--er-gold-ink);margin-bottom:6px}

/* ── the first page ── */
.er-cover{margin:0 -40px 8px;background:var(--er-paper)}
.er-band{position:relative;background:var(--er-deep);color:#fff;padding:34px 40px 38px;border-bottom:4px solid var(--er-gold)}
.er-band-top{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;color:${P.goldOnGreen};font-size:10.5px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;border-bottom:1px solid rgba(217,190,133,.35);padding-bottom:14px}
.er-band-main{display:flex;justify-content:space-between;align-items:center;gap:34px;margin-top:34px}
.er-root .er-band h1{color:#FBF8F0;font-size:clamp(36px,4.8vw,62px)}
.er-band-sector{color:#D5E0DA;font:400 18px/1.4 var(--er-serif);margin-top:14px!important}
.er-band-facts{color:#C3D2CA;font-size:12.5px;margin-top:12px!important}
.er-band-facts span+span{border-left:1px solid rgba(217,190,133,.55);margin-left:10px;padding-left:10px}
.er-band-score{text-align:center;flex:0 0 auto}
.er-score-ring{width:138px;height:138px;border-radius:50%;display:grid;place-items:center;position:relative;margin:0 auto 12px}
.er-score-ring:before{content:"";position:absolute;inset:7px;border-radius:50%;background:var(--er-deep)}
.er-score-ring strong,.er-score-ring span{position:relative;z-index:1;display:block;text-align:center}
.er-score-ring strong{font:600 40px/1.05 var(--er-serif)}
.er-score-ring span{color:#C3D2CA;font-size:11px}
.er-score-label{color:${P.goldOnGreen};font-weight:600;letter-spacing:.16em;text-transform:uppercase;font-size:13px}
.er-score-note{color:#C3D2CA;font-size:11.5px;margin-top:5px}
.er-cover-body{padding:36px 40px 0}
.er-root .er-headline{font-size:clamp(27px,3.1vw,38px);line-height:1.14}
.er-headline-sub{color:var(--er-muted);font:400 16.5px/1.5 var(--er-serif);margin-top:12px!important}
.er-cover-pair{display:grid;grid-template-columns:1fr 1fr;border-top:1.5px solid var(--er-deep);border-bottom:1px solid var(--er-line);margin:26px 0 0}
.er-cover-pair>div{padding:14px 0 15px}
.er-cover-pair>div+div{border-left:1px solid var(--er-line);padding-left:26px}
.er-cover-pair span{color:var(--er-muted);font-size:10.5px;text-transform:uppercase;letter-spacing:.07em;font-weight:500}
.er-cover-pair .er-prov{color:var(--er-slate);font-size:9px}
.er-cover-pair strong{display:block;font:600 28px/1.25 var(--er-serif);color:var(--er-deep)}
.er-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}
.er-metrics .er-metric{padding:17px 18px 16px 0;border-bottom:1px solid var(--er-line)}
.er-metrics .er-metric:not(:nth-child(3n+1)){padding-left:20px;border-left:1px solid var(--er-line)}
.er-cover-thesis{display:grid;grid-template-columns:minmax(0,1.9fr) minmax(0,1fr);gap:34px;margin-top:30px;align-items:start}
.er-cover-thesis h3{margin-bottom:7px}
.er-cover-thesis p{color:var(--er-ink);font:400 14.5px/1.58 var(--er-serif)}
.er-cover-stamp{border-left:2px solid var(--er-gold);color:var(--er-muted);padding:2px 0 2px 16px;font-size:12.5px}
.er-cover-stamp strong{display:block;font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;margin-bottom:3px;color:var(--er-gold-ink)}
.er-cover-bottom{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:34px 40px 0;padding-top:12px;color:var(--er-muted);font-size:10.5px;text-transform:uppercase;letter-spacing:.05em}

/* ── sections ── */
.er-section{padding-top:56px;scroll-margin-top:20px}
.er-section-head{display:grid;grid-template-columns:auto minmax(0,1fr);gap:0 20px;border-top:1.5px solid var(--er-deep);padding-top:14px;margin-bottom:22px}
.er-num{font:400 46px/.95 var(--er-serif);color:var(--er-gold);letter-spacing:-.03em;font-variant-numeric:lining-nums;padding-right:20px;border-right:1px solid var(--er-line)}
.er-section-head p{color:var(--er-muted);margin-top:6px}
.er-grid{display:grid;gap:26px 34px}
.er-grid-4{grid-template-columns:repeat(4,minmax(0,1fr))}
.er-grid-3{grid-template-columns:repeat(3,minmax(0,1fr))}
/* two figures use the width of two, one the whole of it */
.er-grid-3:not(:has(>*:nth-child(3))){grid-template-columns:repeat(2,minmax(0,1fr))}.er-grid-3:not(:has(>*:nth-child(2))){grid-template-columns:minmax(0,1fr)}
.er-grid-2{grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-flow:dense}
.er-grid-2>.er-card:only-child,.er-grid-2>.er-card:last-child:nth-child(odd){grid-column:1/-1}
.er-stack{display:grid;gap:22px}
.er-gap{margin-top:22px}
/* cards of different heights, packed down two columns: no half-empty column beside a long card */
.er-cols{columns:2;column-gap:34px}
.er-cols>*{break-inside:avoid;margin-bottom:24px}
.er-cols>.er-span,.er-cols>[style*="1 / -1"]{column-span:all}
.er-cols:not(:has(>*:nth-child(2))){columns:1}
:is(.er-section,.er-ai-body)>:is(.er-grid,.er-cols,.er-stack,.er-card,.er-verdict,.er-callout,.er-strip,.er-none)+:is(.er-grid,.er-cols,.er-stack,.er-card,.er-verdict,.er-callout,.er-strip,.er-none){margin-top:22px}

/* ── a card: a heading and its content under a thin rule. Plates are for drawings; panels for what must stand apart. ── */
.er-card{border-top:1px solid ${P.lineStrong};padding:13px 0 0;min-width:0}
.er-chart-card{background:var(--er-card);border:1px solid var(--er-line);border-radius:var(--er-radius);padding:18px 20px 16px}
.er-chart-title{display:flex;justify-content:space-between;gap:16px;align-items:start;margin-bottom:13px}
.er-chart-title p{color:var(--er-muted);font-size:12px;margin-top:3px}
.er-dashed{border:1px dashed ${P.lineStrong};border-radius:var(--er-radius);padding:13px 18px}
.er-alert{border:1px solid #D3B4AB;border-left:3px solid var(--er-risk);border-radius:var(--er-radius);padding:14px 18px;background:${P.riskSoft}}
.er-card:has(>table:first-child){border-top:0;padding-top:0}
/* figures in a ruled strip */
.er-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1.5px solid var(--er-deep);border-bottom:1px solid var(--er-line);gap:0}
.er-strip.er-strip-3{grid-template-columns:repeat(3,minmax(0,1fr))}
.er-strip>.er-metric{padding:13px 14px 13px 0}
.er-strip>.er-metric+.er-metric{border-left:1px solid var(--er-line);padding-left:16px}
.er-metric{min-width:0}
.er-metric-label{color:var(--er-muted);font-size:11.5px;font-weight:500}
.er-metric-value{font-size:23px;font-weight:600;line-height:1.25;letter-spacing:-.015em;color:var(--er-deep);margin-top:3px}
.er-metric-long{font-size:18px;line-height:1.35}
.er-metric-pair{font-size:16px;letter-spacing:-.02em}
.er-whole{white-space:nowrap}
.er-sep{color:var(--er-paper);user-select:text}
.er-said>span{display:block}.er-said>span+span{margin-top:5px}
/* the points of a list: the same short stroke wherever they are printed */
.er-points{list-style:none;padding:0!important}.er-points>li{position:relative;padding-left:13px}.er-points>li+li{margin-top:4px}
.er-points>li:before{content:"";position:absolute;left:0;top:.62em;width:5px;height:1.5px;background:var(--er-gold)}
.er-metric-foot{font-size:11.5px;line-height:1.4;color:var(--er-muted);margin-top:2px}
/* the section's one-line reading */
.er-verdict{border:0;border-left:3px solid var(--er-gold);background:${P.goldSoft};border-radius:0;padding:16px 22px 17px}
.er-accent-line{display:none}
.er-verdict h3{margin-bottom:5px;font-size:20px}
.er-verdict p,.er-verdict ul{font:400 15.5px/1.5 var(--er-serif)!important;color:var(--er-ink)!important;max-width:900px;margin-top:0!important}
.er-callout{display:flex;gap:13px;align-items:flex-start;border:1px solid var(--er-line);border-left:3px solid var(--er-gold);border-radius:0 var(--er-radius) var(--er-radius) 0;padding:13px 18px;background:var(--er-gold-soft);color:var(--er-ink);font-size:12.5px}
.er-callout strong{display:block;color:var(--er-gold-ink);margin-bottom:2px}
.er-callout-risk{background:${P.riskSoft};border-left-color:var(--er-risk);color:var(--er-ink)}.er-callout-risk strong{color:var(--er-risk)}.er-callout-risk .er-icon{border-color:var(--er-risk);color:var(--er-risk)}
.er-callout-blue{background:${P.head};border-left-color:${P.sageEdge};color:var(--er-muted)}
.er-callout-blue strong{color:var(--er-deep)}
.er-icon{width:19px;height:19px;border-radius:50%;display:grid;place-items:center;flex:0 0 auto;border:1.2px solid var(--er-gold);color:var(--er-gold-ink);font:italic 600 12px var(--er-serif)}
.er-callout-blue .er-icon{border-color:${P.sageEdge};color:var(--er-deep)}
.er-mini-stat{display:flex;justify-content:space-between;gap:14px;border-bottom:1px solid var(--er-line);padding:8px 0;font-size:12.5px}
.er-mini-stat>span:first-child{flex-shrink:1;min-width:0;color:var(--er-muted)}
.er-mini-stat strong{text-align:right;flex-shrink:0;max-width:60%;color:var(--er-ink);font-weight:600}
.er-hospital{border-left:2px solid var(--er-sage);padding-left:12px}
.er-hospital h4{margin-bottom:3px}
.er-hospital p{font-size:12px;color:var(--er-muted);margin:0}
.er-hospital p b{font-size:17px;color:var(--er-deep);font-weight:600}

/* two measures that must not be mistaken for each other: side by side, each under its own name and rule */
.er-compare>div{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 24px;margin-top:0!important}
.er-compare>div>p{grid-column:1/-1;margin:0!important}
.er-compare>div>p:nth-child(2),.er-compare>div>p:nth-child(3){grid-column:auto;border-top:2px solid ${P.sageEdge};padding-top:7px}
.er-compare>div>p:nth-child(3){border-top-color:${P.gold}}
.er-compare>div>p:nth-child(4):nth-last-child(2),.er-compare>div>p:nth-child(5):last-child{grid-column:auto}
.er-compare>div>p:is(:nth-child(2),:nth-child(3))>b:first-child{display:block;font:600 1.22em/1.3 var(--er-serif);color:var(--er-deep)!important;margin-bottom:3px}
/* two sentences that go on after their first words keep them in the line */
.er-compare-run>div>p:is(:nth-child(2),:nth-child(3))>b:first-child{display:inline;font:inherit;font-weight:700}
/* where the profit comes from: its lines in two columns, the sentence under both */
.er-core>div{columns:2;column-gap:28px}.er-core>div>div{break-inside:avoid}.er-core>div>p{column-span:all}
/* the figure Screener prints, and the one without the assets sold: two amounts, two definitions, both marked */
.er-fcf>div>div:is(:nth-child(1),:nth-child(5)){box-shadow:inset 3px 0 0 ${P.sageEdge};padding-left:10px!important}
.er-fcf>div>div:nth-child(5){box-shadow:inset 3px 0 0 ${P.gold}}
/* the master score across the page: figures left, what each part means right */
.er-master{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);column-gap:28px}
.er-master>.er-chart-title{grid-column:1/-1}
.er-master>.er-mini-stat,.er-master>table{grid-column:1}
.er-master>p{grid-column:2;grid-row:2/6;align-self:start;margin-top:0!important}
.er-dated{list-style:none!important;padding:0!important}
.er-dated>li{display:grid;grid-template-columns:84px minmax(0,1fr);gap:0 14px;padding:5px 0;border-bottom:1px solid var(--er-line);margin:0!important}
.er-date{color:var(--er-deep);white-space:nowrap}
/* what to look at next: the date and the list to watch, then the better and the worse side by side */
.er-monitor{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 28px}.er-monitor>*{margin-bottom:0!important}
.er-cross p+p{border-top:1px solid var(--er-line);padding-top:6px}

/* ── charts ── */
.er-key{display:flex;gap:6px 20px;margin-top:10px;padding-top:9px;border-top:1px solid ${P.lineSoft};flex-wrap:wrap;font-size:11px;color:var(--er-muted)}
.er-key>span{display:inline-flex;align-items:center;gap:7px}
.er-key svg{flex:none}
.er-root .recharts-text{font-size:11.5px}
.er-root .recharts-cartesian-grid line{stroke:${P.lineSoft};stroke-dasharray:none}
.er-root .recharts-polar-grid path,.er-root .recharts-polar-grid line,.er-root .recharts-polar-grid polygon{stroke:var(--er-line)}
.er-radar{--accent-gold:${P.green2}}
.er-peers{--accent-gold:#4B7A67;--accent-yellow:${P.gold}}
.er-peers .recharts-cartesian-axis-line{stroke:${P.lineStrong}}
.er-pair{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:18px;align-items:stretch}
.er-pair>:only-child{grid-column:1/-1}
.er-chart-table{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);gap:22px;align-items:start}
.er-chart-table>:only-child{grid-column:1/-1}

/* ── how the score is made ── */
.er-score>div>.er-card:first-child{border-top:0;padding-top:0}
.er-score th{white-space:normal!important}
.er-root .er-score th.se-title{background:none!important;border:0!important;padding:0!important;text-transform:none;letter-spacing:0;font-weight:400}
.er-score tr:has(>.se-title)+tr>th{border-top:1.5px solid var(--er-deep)}
.er-score th:first-child,.er-score td:first-child:not([style*="background"]){padding-left:8px!important}
.er-score th:last-child,.er-score td:last-child{padding-right:8px!important}
.er-score [style*="border-radius: 10px"]{border-radius:4px!important}
.er-score-part{border-top:1px solid ${P.lineStrong}}
.er-score .se-avg>td{font-weight:500!important;color:var(--er-muted)!important}
.er-score .se-step>td{padding-left:8px!important}.er-score .se-step>td:first-child{box-shadow:inset 3px 0 0 ${P.gold};padding-left:14px!important}
.er-score .se-final>td{background:${P.sageSoft}!important;color:var(--er-deep)!important;border-top:1px solid var(--er-deep)}
/* the smaller measures inside a measure stand in the same columns as the rest */
@media print,(min-width:701px){
.er-score table:not(.se-sum){table-layout:fixed}
.er-score td>table{table-layout:fixed;width:calc((100% + 20px)/.56)!important;margin-left:-8px}
.er-score td>table td:first-child:not([style*="background"]){width:56%;padding-left:22px!important}.er-score td>table td:nth-child(2){width:14%}
.er-score td>table tr:last-child td{border-bottom:0!important}
/* the smaller measures: behind a rule of their own, their shares and points quiet, so that a share of the blend is not read as a share of the part */
.er-score td>table td:first-child:not([style*="background"]){box-shadow:inset 9px 0 0 var(--er-paper),inset 11px 0 0 var(--er-sage)}
.er-score td>table td:nth-child(n+4){color:var(--er-muted)!important}
}
.er-deals{border-top:0!important;padding-top:0!important}.er-deals h4{margin-top:0!important}

/* ── what the company buys, makes and sells ── */
.er-root .vc-col{border:0!important;border-top:2px solid var(--er-gold)!important;border-radius:0!important;background:var(--er-card);padding:11px 13px!important}
.er-root .vc-col:first-child{flex:.8 1 0!important}.er-root .vc-col:nth-child(3){flex:var(--vc-makes,1.2) 1 0!important}.er-root .vc-col:last-child{flex:var(--vc-sells,2.1) 1 0!important}

/* ── risks: a register, not a set of cards ── */
.er-register>.er-risk:first-child{border-top:1.5px solid var(--er-risk)}
.er-register-good>.er-risk:first-child{border-top-color:var(--er-good)}
.er-register>.er-risk{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,2fr);gap:4px 22px;padding:12px 0 12px 14px;border-bottom:1px solid var(--er-line);box-shadow:inset 3px 0 0 #C9A199}
.er-register-good>.er-risk{box-shadow:inset 3px 0 0 ${P.sage}}
.er-risk .er-tag{display:block;text-transform:uppercase;letter-spacing:.07em;font-size:9.5px;margin-bottom:3px}
.er-risk h3{font-size:15.5px}
.er-risk p{color:var(--er-muted);font-size:13px}
.er-lines{margin:0;padding:0!important;list-style:none}
.er-lines>li{padding:7px 0;margin:0!important;border-bottom:1px solid var(--er-line)}

/* ── calls, news ── */
.er-halves{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:26px;align-items:start}
.er-pairing{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 34px;align-items:start}
.er-highlight-topic{margin-bottom:14px}
.er-highlight-topic ul{list-style:none;padding:0!important}
.er-highlight-topic li{position:relative;padding-left:13px}
.er-highlight-topic li:before{content:"";position:absolute;left:0;top:.62em;width:5px;height:1.5px;background:var(--er-gold)}
.er-news{margin:0;padding:0;list-style:none;columns:2;column-gap:34px}
.er-news>li{break-inside:avoid;padding:10px 0;border-bottom:1px solid var(--er-line)}
.er-news>li>:first-child{font:600 13.5px/1.35 var(--er-serif)!important;color:var(--er-deep)}

/* ── the language model's part: set apart from what is worked out ── */
.er-ai{--er-deep:#4A2A22;--er-line:#E2D9D1}
.er-ai .er-section-head{border-top-color:${P.ai}}
.er-ai .er-num{color:${P.ai}}
.er-ai .er-eyebrow{color:${P.ai}}
.er-ai .er-checks{border:1px dashed #C9A99A;border-radius:var(--er-radius);background:var(--er-card);padding:9px 14px 10px;margin-bottom:16px}.er-ai .er-checks p+p{margin-top:6px!important}
.er-ai .er-verdict{border-left-color:${P.ai};background:#F5ECE5}
.er-ai .er-card{border-top-color:#D8C9BE}
/* its points: one line each, marked by a stroke, not printed in colour */
.er-ai .er-card .er-tag,.er-ai .er-ai-body li{display:block;position:relative;width:100%;padding:0 0 0 13px;font:400 12.5px/1.5 Inter,sans-serif;letter-spacing:0;color:var(--er-ink)}
.er-ai .er-ai-body ul{padding-left:0!important}
.er-ai .er-card .er-tag:before,.er-ai .er-ai-body li:before{content:"";position:absolute;left:0;top:.68em;width:6px;height:1.5px;background:${P.ai}}
.er-ai .er-card .er-tag-good:before{background:var(--er-good)}
.er-ai .er-prose{font:400 13.5px/1.58 var(--er-serif)!important;color:var(--er-ink)!important}
.er-none{border:1px dashed #C9A99A;border-radius:var(--er-radius);background:#FBF5EF;padding:24px 34px;text-align:center;color:var(--er-muted);font-size:12.5px}
.er-none .er-icon{margin:0 auto 9px;border-color:${P.ai};color:${P.ai}}
.er-none strong{display:block;font:600 18px/1.3 var(--er-serif);color:var(--er-deep);margin-bottom:4px}
.er-case{border:1px solid var(--er-line);border-top:3px solid var(--er-good);background:var(--er-card);padding:14px 18px}
.er-case-bear{border-top-color:var(--er-risk)}

/* ── the closing appendix ── */
.er-appendix{font-size:12.5px}
.er-appendix h3{font-size:16px}
.er-source-list{margin:0;padding:0;list-style:none;color:var(--er-muted);font-size:12px}
.er-source-list li{margin:0;padding:7px 0;border-bottom:1px solid var(--er-line)}
.er-footer{margin-top:40px;padding-top:14px;border-top:1.5px solid var(--er-deep);display:flex;justify-content:space-between;gap:20px;color:var(--er-faint);font-size:11px;flex-wrap:wrap}
.er-peer-note{font-size:11.5px;color:var(--er-faint);margin-top:9px!important}

@media screen and (max-width:1050px){.er-shell{grid-template-columns:minmax(0,1fr)}.er-rail{position:relative;height:auto;padding:18px 22px}.er-rail-title,.er-toc{display:none}.er-main{padding:20px}.er-cover{margin:0 -20px 8px}.er-band{padding:26px 20px}.er-cover-body{padding:28px 20px 0}.er-cover-bottom{margin:28px 20px 0}.er-strip,.er-grid-4{grid-template-columns:repeat(2,1fr)}}
@media screen and (max-width:700px){.er-card{overflow-x:auto}.er-pairing,.er-grid-3,.er-grid-2,.er-grid-4,.er-cover-thesis,.er-pair,.er-chart-table{grid-template-columns:minmax(0,1fr)}.er-cols,.er-news{columns:1}.er-metrics{grid-template-columns:1fr 1fr}.er-band-main{flex-direction:column;align-items:flex-start}.er-num{display:none}.er-register>.er-risk{grid-template-columns:minmax(0,1fr)}}

@media print{
/* The page has no side margin: the content keeps its own (PT.side), so the cover's band can reach the edges and a rule that ends at the
   content's edge is not cut. Page colour, running header and footer: pageFurniture() above. Sizes are PT's, in points. */
html,body{background:${P.paper}!important}
.er-root{background:none;font-size:${PT.body}pt;line-height:1.45;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.er-shell{display:block}
.er-rail,.er-topbar,.er-button{display:none}
.er-main{max-width:none;width:100%;padding:0 ${PT.side}mm}
.er-root h2{font-size:${PT.headline}pt;line-height:1.2;text-wrap:pretty}
.er-root h3{font-size:${PT.sub}pt}
.er-root h4{font-size:${PT.minor}pt!important}
/* The shared notes carry a screen's sizes in their markup. On paper there are two: text, and note. */
.er-main [style*="font-size: 12"],.er-main [style*="font-size: 13"]{font-size:${PT.body}pt!important}
.er-main [style*="font-size: 10"],.er-main [style*="font-size: 11"]{font-size:${PT.note}pt!important;line-height:1.45}
.er-card div[style*="space-between"],.er-card div[style*="grid-template-columns: minmax(120px"],.er-mini-stat{font-size:${PT.table}pt!important}
.er-card p[style*="font-size: 11.5"],.er-prose-note p{font-size:9pt!important}

/* first page */
.er-cover{margin:0 -${PT.side}mm;min-height:276mm;display:flex;flex-direction:column;break-after:page}
.er-band{padding:13mm ${PT.side}mm 11mm;border-bottom-width:3pt}
.er-band-top{font-size:8pt;letter-spacing:.14em}
.er-band-main{margin-top:10mm;gap:10mm}
.er-root .er-band h1{font-size:${PT.company}pt;line-height:1.06}
.er-root .er-band h1.er-long-name{font-size:28pt}
.er-root .er-band h1.er-longer-name{font-size:21pt;line-height:1.12}
.er-root .er-band h1.er-longest-name{font-size:16pt;line-height:1.16}
.er-band-sector{font-size:12.5pt;margin-top:10pt!important}
.er-band-facts{font-size:9pt;margin-top:9pt!important}
.er-score-ring{width:43mm;height:43mm;margin-bottom:9pt}
.er-score-ring:before{inset:2.1mm}
.er-score-ring strong{font-size:${PT.score}pt}
.er-score-ring span{font-size:9pt}
.er-score-label{font-size:11pt}
.er-score-note{font-size:9pt}
.er-cover-body{padding:7.5mm ${PT.side}mm 0}
.er-root .er-headline{font-size:${PT.coverHeadline}pt;line-height:1.18}
.er-headline-sub{font-size:11pt;line-height:1.45;margin-top:7pt!important}
/* the rating and the score stand in the ring above; here they are a quiet line of record */
.er-cover-pair{margin-top:6mm;border-top-width:1pt}
.er-cover-pair{grid-template-columns:.86fr 1.14fr}
.er-cover-pair>div{display:flex;justify-content:space-between;align-items:baseline;gap:10pt;padding:6.5pt 0}
.er-cover-pair>div+div{padding-left:14pt}.er-cover-pair>div:first-child{padding-right:14pt}
.er-cover-pair span,.er-cover-pair .er-prov{font-size:8pt}
.er-cover-pair strong{font-size:12.5pt;white-space:nowrap}
.er-metrics .er-metric{padding:9.5pt 12pt 9.5pt 0}
.er-metrics .er-metric:not(:nth-child(3n+1)){padding-left:14pt}
.er-cover .er-metric-label{font-size:9pt}
.er-cover .er-metric-value{font-size:18pt;line-height:1.25}.er-cover .er-metric-long{font-size:14pt;line-height:1.6}.er-cover .er-metric-pair{font-size:12.5pt;line-height:1.7}
.er-cover-thesis{margin-top:6mm;gap:9mm;grid-template-columns:minmax(0,2.3fr) minmax(0,1fr)}
.er-cover-thesis p{font-size:11pt;line-height:1.5}
.er-cover-stamp{font-size:9pt;padding-left:11pt}.er-cover-stamp strong{font-size:8pt}
.er-cover-bottom{margin:auto ${PT.side}mm 0;padding-bottom:3mm;font-size:8pt;break-inside:avoid}

/* A section starts where the last one ends, under its own strong rule. Its heading never stands alone at the foot of a page. */
/* a margin, not padding: it goes away at the top of a page */
.er-section{padding-top:0;margin-top:24pt}
.er-cover+.er-section{margin-top:0}
.er-section-head{margin-bottom:13pt;padding-top:9pt;gap:0 13pt;break-after:avoid;break-inside:avoid;border-top-width:1.2pt}
.er-num{font-size:32pt;padding-right:13pt}
.er-eyebrow{font-size:8.5pt;letter-spacing:.13em;margin-bottom:3pt}
.er-section-head p{margin-top:4pt;font-size:9.5pt}
/* What must not split: a drawing, a figure, a row, a small card. What may: a long table, a list, a note. */
.er-card,.er-metric,.er-risk,.er-verdict,.er-callout,.er-mini-stat,.er-hospital,.er-strip,.er-none,.er-case{break-inside:avoid}
.er-card-flowing,.er-stack>.er-card:has(table),.er-section>.er-card:has(table),.er-span:has(table),.er-card:has(ul>li:nth-child(5)),.er-case:has(li:nth-child(9)){break-inside:auto}
.er-cols>.er-card:not(.er-span){break-inside:avoid}
.er-chart-card:not(:has(table)){break-inside:avoid}
.er-highlight-topic,tr,.er-card li,.er-case li,.er-compare p,.er-section>p,.er-card p:has(+table){break-inside:avoid}
/* a card of one short table goes over whole: split, it leaves its top line or its first sentence behind */
.er-master,.er-card:has(>table:only-of-type):not(:has(>table>tbody>tr:nth-child(7)),:has(li:nth-child(4)),:has(ul~ul),:has(.er-quote)){break-inside:avoid!important}
.er-card table+p{break-before:avoid}
.er-card p:has(+table){margin-bottom:4pt}
.er-fcf>div>div>strong{white-space:normal!important;flex-shrink:0;max-width:64%;text-align:right}
.er-cover+.er-alert{margin-top:0!important}
/* a short table, and a card of two or three topics, stay whole; a line that leads into a table stays with it */
.er-root table:not(:has(>tbody>tr:nth-child(6)),:has(table),:has(.er-quote)),.er-card-flowing:has(.er-highlight-topic):not(:has(.er-highlight-topic:nth-child(4))){break-inside:avoid}
.er-section-head+.er-keep,.er-card p:has(+table),.er-score-part>div:first-child:not(:has(table)){break-after:avoid}
/* no page ends on a table's first row or begins on its last */
.er-root table:not(:has(table))>tbody>tr:is(:first-child,:nth-last-child(2)){break-after:avoid}
.er-with-last,.er-register>.er-risk:first-child,.er-appendix>.er-callout{break-before:avoid}
.er-cols:not(:has(>*:nth-child(2)))>.er-highlight-topic ul,.er-topics>.er-highlight-topic:last-child:nth-child(odd) ul{columns:2;column-gap:6mm}
/* the topics of a call in pairs, the last odd one across the page: down two columns, a page could begin with all that is left in one of them */
.er-cols.er-topics:has(>*:nth-child(2)){display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 6.5mm}.er-topics>.er-highlight-topic:last-child:nth-child(odd){grid-column:1/-1}
.er-pairing{column-gap:6.5mm;break-inside:avoid}
thead{display:table-header-group;break-after:avoid}
.er-chart-title,.er-card h4,.er-lead{break-after:avoid;break-inside:avoid}
.er-card p{orphans:3;widows:3}
.er-grid{gap:14pt 6.5mm}
.er-stack{gap:14pt}
/* stacked, not a grid: in a grid the rule that keeps a card with the one before it is not followed */
.er-stack:has(>.er-with-last),.er-stack.er-wide{display:block}.er-stack:has(>.er-with-last)>*+*,.er-stack.er-wide>*+*{margin-top:14pt}
.er-section>.er-gap{margin-top:14pt}
.er-with-last .er-chart-title>div{display:flex;align-items:baseline;gap:10pt}.er-with-last .er-chart-title p{margin:0}
.er-pairs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:6.5mm}.er-pairs>.er-chart-title,.er-pairs>p{grid-column:1/-1}.er-pairs>.er-chart-title{margin-bottom:0}
/* the blocks of two columns end with their own space: what follows adds none */
.er-section>.er-cols+*,.er-ai-body>.er-cols+*{margin-top:2pt!important}
.er-card:has(>.er-news):not(.er-news-long){break-inside:avoid!important}.er-news-long{break-inside:auto!important}
.er-cols:not(:has(>*:nth-child(2))){display:block;columns:auto}
.er-chart-card:has(.er-chart-table){break-inside:avoid!important}
.er-caveat{break-inside:avoid;break-before:avoid}.er-ai .er-checks{break-after:avoid}.er-close{break-before:avoid;margin-top:4pt!important}.er-end{break-before:avoid;margin-top:7pt!important}.er-card>p:last-child{break-before:avoid}
/* a table's notes stay with it, and a table of ten rows or fewer stays whole with them */
table+.er-legend,.er-legend+.er-peer-note,table+.er-peer-note,.er-peer-note+.er-peer-note{break-before:avoid}
.er-card-flowing:has(>.er-peer-note):has(>table>tbody>tr):not(:has(>table>tbody>tr:nth-child(11))){break-inside:avoid!important}
.er-cols{column-gap:6.5mm}
.er-cols>*{margin-bottom:14pt}
.er-cols>.er-span,.er-cols>[style*="1 / -1"]{margin-top:12pt}
.er-cols>.er-span:first-child{margin-top:0}
/* cards that all go across the page are no columns: as columns the browser moves them whole to the next page and leaves their heading behind */
.er-cols:has(>.er-span):not(:has(>.er-card:not(.er-span))){display:block;columns:auto}
:is(.er-section,.er-ai-body)>:is(.er-grid,.er-cols,.er-stack,.er-card,.er-verdict,.er-callout,.er-strip,.er-none)+:is(.er-grid,.er-cols,.er-stack,.er-card,.er-verdict,.er-callout,.er-strip,.er-none){margin-top:14pt!important}

/* tables lay out at the page's width; a heading is never cut inside a word, except in the peer table with one column a company */
[style*="overflow"]{overflow:visible!important}
.er-root table,.er-root td{font-size:${PT.table}pt!important}
.er-root td{padding:4.6pt 6pt;line-height:1.38;overflow-wrap:break-word}
.er-root th{font-size:${PT.tableHead}pt!important;padding:5pt 6pt;letter-spacing:.015em;word-break:normal;overflow-wrap:normal;hyphens:none}
.er-card td.er-right:has(>span[style*="nowrap"]){white-space:nowrap}
.er-root .er-table-wide td{padding-left:2pt;padding-right:3pt;font-size:8.5pt!important}
.er-root .er-table-wide th{letter-spacing:0;font-size:${PT.mark}pt!important;padding-left:2pt;padding-right:3pt;white-space:nowrap}.er-table-wide th:first-child{width:24%}
.er-table-wide+.er-table-wide{margin-top:9pt}
.er-methods{table-layout:fixed}.er-methods th:first-child{width:15%}.er-methods th:nth-child(2){width:14.5%}.er-methods th:nth-child(3){width:10.5%}.er-methods th:nth-child(4){width:14%}
/* a period, a year or a quarter stays on one line */
:is(.er-grid,.er-chart-table) table:has(>tbody>tr:nth-child(4)):not(:has(>tbody>tr:nth-child(5)))>tbody>tr>td:first-child:not(:has(*)),.er-tight td:not(:last-child),.er-peer-table td:not(:first-child){white-space:nowrap}
.er-mark-letter{font-size:${PT.mark}pt;font-weight:600}
.er-root td .er-prov{font-size:${PT.mark}pt}

/* cards, figures, notes */
.er-card{padding-top:9pt}
.er-chart-card{padding:11pt 13pt 10pt}
.er-chart-title{margin-bottom:7pt}
.er-chart-title p{font-size:9pt;margin-top:2pt}
.er-muted{font-size:${PT.table}pt}
.er-metric-label{font-size:9pt}
.er-metric-value{font-size:${PT.metric}pt}.er-metric-long{font-size:12pt;line-height:1.4}.er-strip>.er-metric:has(.er-metric-pair){padding-right:3pt}.er-strip>.er-metric+.er-metric:has(.er-metric-pair){padding-left:8pt}
.er-strip .er-metric-pair{font-size:10pt;letter-spacing:-.02em;line-height:1.4;text-wrap:balance}
.er-metric-foot{font-size:${PT.note}pt}
.er-strip{border-top-width:1.2pt}
.er-strip>.er-metric{padding:9pt 9pt 9pt 0}.er-strip>.er-metric+.er-metric{padding-left:10pt}
.er-prov{font-size:${PT.mark}pt;letter-spacing:.03em}
.er-status{font-size:8.5pt}
.er-tag{font-size:8.5pt}
.er-mini-stat{padding:4.6pt 0}
.er-hospital p{font-size:9pt}.er-hospital p b{font-size:14pt}
.er-verdict{padding:11pt 15pt 12pt}
.er-verdict h3{font-size:14pt}
.er-verdict p,.er-verdict ul{font-size:11pt!important;line-height:1.45!important}
.er-callout{padding:10pt 13pt;font-size:9.5pt}
.er-source-list{font-size:9pt}.er-peer-note,.er-legend{font-size:${PT.note}pt}
.er-source-list{margin-top:7pt!important}.er-source-list li{padding:4.5pt 0}
.er-legend{margin-top:6pt!important}.er-peer-note{margin-top:6pt!important}
/* facts of one card in two columns, and two measures that must not be mistaken for each other side by side, each under its own name */
.er-facts{columns:2;column-gap:6.5mm}
.er-facts>*{break-inside:avoid}.er-facts>p{break-before:avoid}
/* a short set of figures, the comparison under it and the notes on what was left out are each read as one */
.er-facts:has(>.er-mini-stat),.er-compare,.er-ai .er-checks{break-inside:avoid}
.er-compare{margin-top:9pt}
.er-key-fig strong{font:600 14pt/1.15 var(--er-serif);color:var(--er-deep)}
.er-key-fig{align-items:baseline}

.er-periods>div{display:block!important;columns:2;column-gap:6.5mm}.er-periods>div>div{margin-bottom:10pt;break-inside:auto}.er-periods>div>div>div:first-child{break-after:avoid}.er-periods li{break-inside:avoid}

/* drawings */
.er-key{font-size:9pt;margin-top:6pt;padding-top:6pt}
.er-root .recharts-text,.er-radar text{font-size:8.5pt}
.er-root .er-radar .recharts-polar-angle-axis-tick text{font-size:9.5pt}
.er-root .er-bar-label{font-size:9pt}
.er-root .er-peers .recharts-label{font-size:8.5pt}
.er-root .recharts-legend-item-text{font-size:9pt;color:var(--er-ink)!important}
/* two or three years are not a history: their chart takes half the width, its name and key stand beside it */
.er-chart-few{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.75fr);grid-template-rows:auto 1fr;column-gap:14pt}
.er-chart-few>.recharts-responsive-container{grid-column:2;grid-row:1/3}
.er-chart-few>.er-key{grid-column:1;grid-row:2;align-self:end;flex-direction:column;border-top:0}

/* the score: a rule stands under its measure, as the section says; the average, what moves it, and the score each look different */
.er-score .se-rule{line-height:1.3}.er-score table:has(table)>tbody>tr:nth-last-child(2){break-after:avoid}.er-score table:not(.se-sum) td:not(:first-child){white-space:nowrap}.er-score h3{font-size:${PT.sub}pt!important;color:var(--er-deep)!important}.er-score th{color:var(--er-deep)!important}
.er-score .se-sum th:nth-child(2){width:27%!important}.er-score .se-sum td,.er-score .se-sum th{white-space:nowrap!important}.er-score .se-sum td[colspan]{white-space:normal!important}
.er-score .se-sum td{padding-top:5pt!important;padding-bottom:5pt!important}
.er-score .se-step>td{padding-top:5pt!important;padding-bottom:5pt!important}
/* the average, what moves it and the score it ends on are one reckoning: no page comes between them */
.er-score tr:is(.se-avg:has(+.se-step),.se-step,:has(+.se-avg)){break-after:avoid}
.er-score .se-step>td>div{line-height:1.5!important;margin-top:1.5pt}
.er-score .se-title h3{font-size:${PT.sub}pt!important}.er-score .se-title span{font-size:${PT.table}pt!important}.er-score .se-title b{font-size:11pt!important;font-weight:600}
/* a measure made of smaller ones stays with them */
.er-score tr:has(table){break-inside:avoid}
/* stacked, not a grid: a grid lays its rows before the head of a table is repeated on the next page, and the two then overlap */
.er-score>div,.er-score>div>div:last-child{display:block!important}
.er-score .er-card,.er-score .er-dashed{margin-bottom:14pt}

/* the tables under the charts: with a little less room between the parts, all of the section stands on one page */
.er-section>.er-under-charts{margin-top:10pt!important}
.er-section>.er-under-charts .er-mini-stat{padding:3.6pt 0}
/* the score's rule stands under the heading already */
.er-score .er-open>.er-card{border-top:0;padding-top:0}
/* a section that opens with drawings, and the score with its sum: heading and first block go to the next page as one. Drawn as one line's content, which the browser
   never cuts; "avoid" alone it did not follow here, and left the section's rule or the cards' names behind */
.er-open{display:inline-block;width:100%;vertical-align:top}.er-open>.er-section-head{break-after:auto}
.er-pair>.er-chart-card:has(>.er-radar){display:flex;flex-direction:column}.er-pair .er-radar{margin-block:auto}
.er-tech{grid-template-columns:minmax(0,.94fr) minmax(0,1.06fr)}.er-tech>:first-child :is(th,td){padding-left:5px;padding-right:5px}
.er-few{break-inside:avoid}.er-tech>:last-child .er-mini-stat strong{max-width:67%}
.er-dated>li{grid-template-columns:66pt minmax(0,1fr);gap:0 8pt;padding:4pt 0}.er-card h4+.er-dated>li:first-child{break-after:avoid}
/* the deals stay under their heading, and no page begins with the last line of a dated list */
.er-deals{break-inside:avoid!important}.er-dated>li:is(:first-child,:nth-last-child(2)){break-after:avoid}
/* a card with no other to stand beside takes the page's width: in a column of its own it leaves the other half empty */
.er-cols:has(>.er-span):not(:has(>.er-card:not(.er-span)~.er-card:not(.er-span)))>.er-card:not(.er-span){column-span:all}
.er-monitor{gap:8pt 6.5mm;break-inside:avoid}
.er-said>span+span{margin-top:4pt}
/* its separator takes no room, so it never makes a line of its own */
.er-said .er-sep{display:inline-block;width:0;white-space:nowrap}
/* registers, calls, news */
.er-risk h3{font-size:11.5pt}
.er-risk p{font-size:9.5pt}
.er-register>.er-risk{padding:8pt 0 8pt 11pt}
.er-risk .er-tag{font-size:${PT.mark}pt}
.er-news>li>:first-child{font-size:10pt!important}
.er-news>li{padding:6.5pt 0}
.er-news{column-gap:6.5mm}
.er-quote{font-size:10pt;line-height:1.42}
.er-two ul{columns:2;column-gap:6.5mm}
.er-overview-long{columns:2;column-gap:6.5mm;font-size:9.5pt!important;line-height:1.5!important}

/* the language model's part */
.er-ai .er-prose{font-size:10.5pt!important;line-height:1.48!important}
.er-ai .er-card .er-tag,.er-ai .er-ai-body li{font-size:9.5pt}
.er-case{padding:10pt 13pt}

/* the closing appendix */
.er-together{break-inside:avoid}
.er-cross p{line-height:1.5!important;margin-top:5pt!important}.er-cross p+p{padding-top:5pt}
.er-appendix{font-size:9.5pt}
.er-appendix h3{font-size:12pt}
.er-appendix .er-grid>.er-card{break-inside:avoid!important}
.er-appendix .er-eyebrow,.er-appendix h3{break-after:avoid}.er-appendix .er-source-list li{padding:2.8pt 0}.er-appendix .er-source-list{margin-top:5pt!important;line-height:1.36}
a[href]{color:inherit;text-decoration:none}
.er-footer{margin-top:14pt;padding-top:8pt;font-size:8pt;break-before:avoid}
}
`;
