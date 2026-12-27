// What a page says and how it is laid out. facts(): tables by column name, and every piece of text. layout(): faults a reader would meet.
window.__facts = () => {
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const seen = (e) => { const s = getComputedStyle(e); return s.display !== "none" && s.visibility !== "hidden"; };
  const tables = [...document.querySelectorAll("table")].filter((t) => t.offsetParent).map((t) => {
    const head = [...(t.tHead?.rows ?? [])].pop();
    const cols = head ? [...head.cells].map((c) => clean(c.dataset.fact ?? c.textContent).replace(/[▲▼↓↑]$/, "").trim()) : [];
    const rows = [...t.tBodies].flatMap((b) => [...b.rows]).filter((r) => !r.dataset.skip).map((r) => [...r.cells].map((c) => clean(c.dataset.fact ?? c.textContent)));
    return { cols, rows };
  });
  const text = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const n = walk.currentNode, p = n.parentElement; if (!p || p.closest("script,style,noscript")) continue; const s = clean(n.textContent); if (s) text.push(s); }
  const titles = [...document.querySelectorAll("[title],[aria-label],[placeholder]")].flatMap((e) => [e.title, e.getAttribute("aria-label"), e.placeholder]).map(clean).filter(Boolean);
  const options = [...document.querySelectorAll("select")].map((e) => ({ label: e.getAttribute("aria-label") || clean(e.closest("label")?.textContent).slice(0, 30), value: e.value, n: e.options.length }));
  const inputs = [...document.querySelectorAll("input")].map((e) => [e.getAttribute("aria-label") || clean(e.closest("label")?.textContent).slice(0, 40), e.type === "checkbox" ? e.checked : e.value]);
  const svg = [...document.querySelectorAll("svg text")].map((e) => clean(e.textContent)).filter(Boolean);
  const paths = [...document.querySelectorAll(".dl-main svg path[d], .dl-main svg polyline[points], .tr-view svg path[d], .tr-view svg polyline[points]")].filter((e) => (e.getAttribute("d") ?? e.getAttribute("points")).length > 150).length;
  return { tables, text, titles, options, inputs, svg, paths, buttons: [...document.querySelectorAll("button")].filter(seen).map((b) => clean(b.textContent) || b.getAttribute("aria-label") || b.title) };
};
const SHEET = ".dl-right-shade, .dl-rc-shade, .dl-rc-box, .ch-side, .cv-drawer, .dl-right, .dl-menu, .dl-pop, .as-shade, .as-form, .ex-box, .ex-shade, [role=dialog], [role=menu]";
window.__layout = () => {
  const out = { pageOverflow: Math.max(0, document.documentElement.scrollWidth - innerWidth, document.body.scrollWidth - innerWidth), clipped: [], tiny: [], covered: [], small: [], nested: [] };
  const vis = (e) => { const b = e.getBoundingClientRect(), s = getComputedStyle(e); return b.width > 1 && b.height > 1 && s.visibility !== "hidden" && s.opacity !== "0"; };
  const name = (e) => `${e.tagName.toLowerCase()}${typeof e.className === "string" && e.className ? "." + e.className.trim().split(/\s+/).slice(0, 2).join(".") : ""}`;
  const inside = (e) => { const b = e.getBoundingClientRect(); return b.left >= -1 && b.right <= innerWidth + 1 && b.top >= 0 && b.bottom <= innerHeight; };
  const says = (e) => e.textContent.replace(/\s+/g, " ").trim().slice(0, 46);
  for (const e of document.querySelectorAll("body *")) {
    if (!(e instanceof HTMLElement) || !vis(e)) continue;
    const s = getComputedStyle(e), own = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (own && s.overflowX === "hidden" && e.scrollWidth > e.clientWidth + 1 && s.webkitLineClamp === "none") out.clipped.push(`${name(e)}: ${says(e)} (${e.clientWidth}/${e.scrollWidth})`);
    if (own && parseFloat(s.fontSize) < 11 && e.tagName !== "OPTION") out.tiny.push(`${name(e)} ${s.fontSize}: ${says(e)}`);
    if (/(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 4 && e.clientHeight > 40) {
      let p = e.parentElement; while (p && !(/(auto|scroll)/.test(getComputedStyle(p).overflowY) && p.scrollHeight > p.clientHeight + 4)) p = p.parentElement;
      if (p && p !== document.documentElement && p !== document.body) out.nested.push(`${name(e)} in ${name(p)}`);
    }
  }
  for (const e of document.querySelectorAll("button, a[href], select, input:not([type=range]), [role=tab]")) {
    if (!vis(e) || !inside(e) || e.disabled || e.closest('[inert]') || /^(View|Open|Dismiss)$/.test(says(e)) && e.matches(".underline")) continue;      // the running-analyses line sits behind the frame, before and after (findings.md)
    const b = e.getBoundingClientRect(), at = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
    let p = e.parentElement, cut = false;      // scrolled out of its own row or column: reachable by scrolling, not covered
    while (p) { const c = p.getBoundingClientRect(), o = getComputedStyle(p); if (/(auto|scroll|hidden|clip)/.test(o.overflowX + o.overflowY) && (b.left + b.width / 2 > c.right || b.left + b.width / 2 < c.left || b.top + b.height / 2 > c.bottom || b.top + b.height / 2 < c.top)) cut = true; p = p.parentElement; }
    // behind something the reader opened (a sheet, a menu, a panel over the chart): expected, closed again with Escape or its button
    const over = at && !at.closest(SHEET)?.contains(e) && at.closest(SHEET);
    if (!cut && !over && at && at !== e && !e.contains(at) && !at.contains(e) && !(at.closest("label") && at.closest("label").contains(e))) out.covered.push(`${name(e)} "${says(e) || e.getAttribute("aria-label")}" under ${name(at)}`);
    const more = getComputedStyle(e, "::after"), grow = (x, y) => more.position === "absolute" && more.content !== "none" ? Math.max(0, -parseFloat(more[x]) || 0) + Math.max(0, -parseFloat(more[y]) || 0) : 0, lab = e.closest("label")?.getBoundingClientRect();
    const wide = Math.max(b.width + grow("left", "right"), lab?.width ?? 0), high = Math.max(b.height + grow("top", "bottom"), lab?.height ?? 0);      // the touch area, not the ink
    if (innerWidth < 768 && !cut && (high < 32 || wide < 28) && e.type !== "checkbox") out.small.push(`${name(e)} ${Math.round(b.width)}x${Math.round(b.height)}: ${says(e) || e.getAttribute("aria-label")}`);
  }
  for (const k of ["clipped", "tiny", "covered", "small", "nested"]) out[k] = [...new Set(out[k])];
  return out;
};
