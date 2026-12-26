"""The report's words, figures and chart data, taken from the drawn page, so that a change of design can be proven to change nothing else.

    uv run python -m scripts.report_ui.parity freeze  OUT_DIR ANALYSIS_ID ...           read the saved analyses once (database, read only)
    uv run python -m scripts.report_ui.parity expected TEMPLATE tests/fixtures/report_ui     list the wanted changes of content, to be read by a person
    uv run python -m scripts.report_ui.parity compare OLD_TEMPLATE NEW_TEMPLATE PAYLOAD.json ... [--pdf OUT_DIR] [--kept DIR]

Everything is drawn from a frozen payload with a fixed clock and no network. Compared: every piece of text with its section, heading and,
inside a table, its row and column; the data given to every chart; and, with --pdf, the text of the printed file against the page.
`--kept` keeps what the old template drew, so that it is drawn once. Page numbers, the running header and foot, the outline, repeated table heads and tick marks
are layout and are not compared.
"""
from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

CLOCK = "2026-12-26T14:00:00+05:30"
WIDTH = int(210 * 96 / 25.4)

# Text nodes in reading order. A run of nodes in one block (a paragraph, a cell, a heading) is one entry: how a sentence is split into
# spans is markup, not content.
EXTRACT = r"""() => {
  const root = document.querySelector('.er-main'), out = [];
  const BLOCK = 'h1,h2,h3,h4,p,li,td,th,button,.er-mini-stat>*,.er-metric>*,.er-key>span,.er-eyebrow,.er-num,.er-tag,.er-cover-pair>div>*,.er-band-top>span,.er-band-facts>span,.er-cover-bottom>span,.er-footer>span,.er-callout strong,.er-score-ring strong,.er-score-ring span,.er-score-label,.er-score-note,div';
  // a table laid out in two groups of columns is one table: its columns say their own place, and what is repeated beside the second is not counted
  const all = [...root.querySelectorAll('table')], ids = new Map(); let count = -1;
  for (const t of all) ids.set(t, t.hasAttribute('data-more') ? count : ++count);
  const split = new Set(all.filter(t => t.hasAttribute('data-more')).map(t => ids.get(t)));
  let section = 'cover', h3 = '', h4 = '', last = null;
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walk.nextNode())) {
    const p = n.parentElement;
    if (!n.textContent.trim() || p.closest('script,style,.recharts-wrapper,.er-topbar,[data-again]') || getComputedStyle(p).display === 'none' || !p.getClientRects().length) continue;
    const s = p.closest('section,footer'); section = s ? (s.id || s.className) : section;
    const b = p.closest(BLOCK), cell = p.closest('td,th'), td = cell && cell.classList.contains('se-title') ? null : cell;   // a part's name in its table's head is a heading
    if (b.tagName === 'H3' && last !== b) { h3 = b.textContent.trim(); h4 = ''; }
    if (b.tagName === 'H4' && last !== b) h4 = b.textContent.trim();
    let where = '', at = null;
    if (td) { const tr = td.parentElement, t = td.closest('table'); const head = tr.parentElement.tagName === 'THEAD', col = +(td.dataset.col ?? td.cellIndex); where = `table ${ids.get(t)} ${head ? 'head' : 'row ' + tr.sectionRowIndex} col ${col}`; if (split.has(ids.get(t))) at = [ids.get(t), head ? -1 : tr.sectionRowIndex, col]; }
    const plain = p.closest('sup') ? '' : n.textContent;      // a raised letter stands on a line of its own in a PDF's text
    if (b === last) { out[out.length - 1].text += n.textContent; out[out.length - 1].plain += plain; }
    else out.push({ section, heading: h3, sub: h4, where, text: n.textContent, plain, at });
    last = b;
  }
  for (const o of out) for (const k of ['text', 'plain']) o[k] = o[k].replace(/\s+/g, ' ').trim();
  for (const id of split) {
    const places = out.flatMap((o, i) => o.at && o.at[0] === id ? [i] : []), blocks = places.map(i => out[i]).sort((x, y) => x.at[1] - y.at[1] || x.at[2] - y.at[2]);
    places.forEach((i, k) => { out[i] = blocks[k]; });
  }
  for (const o of out) delete o.at;
  return out;
}"""

# The data each chart was given, read from the component that drew it (React keeps its inputs beside the element). Colours are design.
CHARTS = r"""() => {
  const KEYS = ['steps', 'series', 'barData', 'lineData', 'lineData2', 'peers', 'subject', 'fixedMetric', 'scores', 'points', 'data'];
  const clean = v => JSON.parse(JSON.stringify(v, (k, x) => /colou?r|fill|stroke|payload/i.test(k) ? undefined : x === undefined ? null : x));
  return [...document.querySelectorAll('.er-main .recharts-wrapper')].map(el => {
    const f = el[Object.keys(el).find(k => k.startsWith('__reactFiber$'))], given = [];
    for (let x = f, i = 0; x && i < 40; x = x.return, i++) {
      const p = x.memoizedProps;
      if (!p || typeof x.type === 'string' || typeof p !== 'object') { if (x.stateNode && x.stateNode.classList && x.stateNode.classList.contains('er-card')) break; continue; }
      const got = {};
      for (const k of KEYS) if (p[k] !== undefined && p[k] !== null && typeof p[k] !== 'function') got[k] = clean(p[k]);
      if (Object.keys(got).length) given.push(JSON.stringify(got));
    }
    const card = el.closest('.er-card'), title = card && card.querySelector('h3');
    // what is written inside the drawing, without the axes' tick marks (how many there are is layout)
    const labels = [...el.querySelectorAll('text')].filter(t => !t.closest('.recharts-cartesian-axis-tick,.recharts-polar-radius-axis-tick')).map(t => t.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean).sort();
    return { title: title ? title.textContent.trim() : '', labels, given: given.length ? JSON.parse(given[given.length - 1]) : null };
  });
}"""


def read(path: Path) -> dict:
    raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    return json.loads(raw)


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def fill(template: str, payload: dict) -> str:
    from app.reporting.html_export_service import _ANALYSIS_TOKEN, _BUNDLE_TOKEN, _inject
    assert template.count(_ANALYSIS_TOKEN) == 1 and template.count(_BUNDLE_TOKEN) == 1
    return template.replace(_ANALYSIS_TOKEN, _inject(payload["analysis"])).replace(_BUNDLE_TOKEN, _inject(payload["bundle"]))


async def draw(browser, html: str, pdf: Path | None = None, clock: str = CLOCK, zone: str = "Asia/Kolkata") -> dict:
    """The page as printed: {text, charts}. No request leaves the machine; the clock stands still."""
    import tempfile
    ctx = await browser.new_context(viewport={"width": WIDTH, "height": 1000}, timezone_id=zone, locale="en-IN")
    asked: list[str] = []
    try:
        page = await ctx.new_page()
        await page.clock.set_fixed_time(clock)

        async def stop(route):
            asked.append(route.request.url)
            await route.abort()
        await page.route(re.compile(r"^https?://"), stop)
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
            f.write(html)
        await page.goto(Path(f.name).as_uri() + "?view=editorial-print", wait_until="load")
        await page.wait_for_selector(".er-root", timeout=30000)
        await page.emulate_media(media="print")
        await page.evaluate("document.fonts.ready")
        await page.wait_for_timeout(1500)
        out = {"text": await page.evaluate(EXTRACT), "charts": await page.evaluate(CHARTS)}
        if pdf:
            from app.reporting import pdf_outline      # as editorial_pdf_service._print, but a fault here is raised
            sections = await page.evaluate(pdf_outline.SECTIONS_JS)
            await page.pdf(path=str(pdf), **pdf_outline.PRINT)
            found, feet = pdf_outline.places(pdf, sections), pdf.with_suffix(".feet")
            await page.evaluate(pdf_outline.FEET_JS, pdf_outline.by_page(found, pdf))
            await page.pdf(path=str(feet), prefer_css_page_size=True, print_background=False)
            pdf_outline.finish(pdf, found, feet)
            feet.unlink()
        Path(f.name).unlink()
        out["asked"] = asked
        return out
    finally:
        await ctx.close()


def differences(old: dict, new: dict, limit: int = 40) -> list[str]:
    """What is not the same, by block and by chart, in order."""
    import difflib
    key = lambda o: (o["section"], o["heading"], o["sub"], o["where"], o["text"])
    a, b = [key(o) for o in old["text"]], [key(o) for o in new["text"]]
    out = []
    for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            out += [f"gone:  {' | '.join(x for x in t if x)}" for t in a[i:j]] + [f"added: {' | '.join(x for x in t if x)}" for t in b[k:m]]
    if len(old["charts"]) != len(new["charts"]):
        out.append(f"charts: {len(old['charts'])} before, {len(new['charts'])} now")
    for x, y in zip(old["charts"], new["charts"]):
        if x["title"] != y["title"] or digest(x["given"]) != digest(y["given"]):
            out.append(f"chart data: {x['title']} / {y['title']}")
        if x["labels"] != y["labels"]:
            out.append(f"chart labels: {x['title']}: gone {[t for t in x['labels'] if t not in y['labels']]}, added {[t for t in y['labels'] if t not in x['labels']]}")
        if x["given"] is None:
            out.append(f"chart without readable data: {x['title']}")
    return out[:limit]


_LOOSE = re.compile(r"[\s\u00ad\u200b]+")
_HYPHEN = str.maketrans({"\u2010": "-", "\u2011": "-", "\u00a0": " "})


def squeeze(s: str) -> str:
    # upper case is a matter of style (small capitals in labels), and a line's end may fall inside a hyphenated word
    return _LOOSE.sub("", s.translate(_HYPHEN)).upper().replace("\ufb01", "FI").replace("\ufb02", "FL")


def missing_in_pdf(text: list[dict], pdf: Path) -> list[str]:
    """Blocks of the page that cannot be read in the printed file. A block may run over a page, so its words are looked for in pieces."""
    raw = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    flat = squeeze(raw)
    lost = []
    for o in text:
        t = squeeze(o["plain"])
        if t in flat:
            continue
        words = [squeeze(w) for w in o["plain"].split()]
        # a block may be cut by a page or column break, or by the cells of a table: then it is read in pieces, each found whole and in full,
        # and there may be only as many pieces as the block has room to be cut into
        at, pieces = 0, 0
        while at < len(words):
            end = at + 1
            if words[at] not in flat:
                break
            while end < len(words) and "".join(words[at:end + 1]) in flat:
                end += 1
            at, pieces = end, pieces + 1
        if at < len(words) or pieces > 2 + len(words) // 40:
            lost.append(f"{o['section']} | {o['heading']} | {o['where']} | {o['text'][:140]}")
    # a short cell ("11.2%") may be found elsewhere: every figure must also be printed at least as often as the page has it
    count = lambda t: Counter(re.findall(r"\d(?:[\d,.]*\d)?", t))
    short = count(" ".join(o["plain"] for o in text)) - count(raw)
    # the reader may drop a space ("Q1 2027" read as "Q12027"): then the bare characters decide
    page = squeeze("|".join(o["plain"] for o in text))
    return lost + [f"printed less often than on the page: {k} ({n} fewer)" for k, n in short.items() if page.count(squeeze(k)) > flat.count(squeeze(k))]


async def compare(old: str, new: str, payloads: list[Path], pdf_dir: Path | None, kept: Path | None = None, at_once: int = 8) -> dict[str, dict]:
    from playwright.async_api import async_playwright
    gate, found = asyncio.Semaphore(at_once), {}
    async with async_playwright() as p:
        browser = await p.chromium.launch()

        async def one(path: Path) -> None:
            async with gate:
                name, payload = path.name.split(".")[0], read(path)
                pdf = pdf_dir / f"{name}.pdf" if pdf_dir else None
                before = kept / f"{digest([old, payload])[:24]}.json" if kept else None
                if before and before.exists():
                    a = read(before)
                else:
                    a = await draw(browser, fill(old, payload))
                    if before:
                        before.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
                b = await draw(browser, fill(new, payload), pdf)
                found[name] = {"blocks": len(a["text"]), "charts": len(a["charts"]), "differences": differences(a, b),
                               "lost": missing_in_pdf(b["text"], pdf) if pdf else [], "asked": sorted(set(a["asked"] + b["asked"])),
                               "text": digest(a["text"]), "chart_data": digest(a["charts"]), "payload": digest(payload)}
        await asyncio.gather(*[one(x) for x in payloads])
        await browser.close()
    return found


def freeze(out: Path, ids: list[str]) -> None:
    from app.infrastructure.database.client import get_db
    from app.reporting.html_export_service import build_export_bundle
    for i in ids:
        db = get_db()
        try:
            analysis, bundle = build_export_bundle(i, db)
            name = ((analysis.get("company_info") or {}).get("symbol") or i).replace("&", "_")
            (out / f"{name}.json").write_text(json.dumps({"analysis": analysis, "bundle": bundle}, default=str, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        finally:
            db.rollback()
            db.close()


def expected(template: str, folder: Path) -> None:
    """Writes NAME.expected.json: what differs from NAME.manifest.json.gz now. Read the list before keeping it: every line is a change of
    content somebody asked for, and the test fails on any other."""
    from playwright.async_api import async_playwright

    async def go() -> None:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            for f in sorted(folder.glob("*.payload.json.gz")):
                name = f.name.split(".")[0]
                now = differences(read(folder / f"{name}.manifest.json.gz"), await draw(browser, fill(template, read(f))), limit=10_000)
                (folder / f"{name}.expected.json").write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                print(name, len(now))
            await browser.close()
    asyncio.run(go())


def main(argv: list[str]) -> int:
    if argv[:1] == ["expected"]:
        expected(Path(argv[1]).read_text("utf-8"), Path(argv[2]))
        return 0
    if argv[:1] == ["freeze"]:
        freeze(Path(argv[1]), argv[2:])
        return 0
    if argv[:1] != ["compare"]:
        print(__doc__)
        return 2
    folder: dict[str, Path | None] = {"--pdf": None, "--kept": None}
    for flag in folder:
        if flag in argv:
            i = argv.index(flag)
            folder[flag], argv = Path(argv[i + 1]), argv[:i] + argv[i + 2:]
            folder[flag].mkdir(parents=True, exist_ok=True)
    found = asyncio.run(compare(Path(argv[1]).read_text("utf-8"), Path(argv[2]).read_text("utf-8"), [Path(x) for x in argv[3:]], folder["--pdf"], folder["--kept"]))
    bad = 0
    for name, r in sorted(found.items()):
        wrong = r["differences"] + [f"not in the PDF: {x}" for x in r["lost"]]
        bad += bool(wrong)
        print(f"{name}: {r['blocks']} blocks, {r['charts']} charts, {'the same' if not wrong else str(len(wrong)) + ' differences'}")
        for w in wrong[:12]:
            print("   ", w[:260])
    print(f"{len(found) - bad} of {len(found)} the same")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
