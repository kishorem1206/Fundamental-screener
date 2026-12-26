"""What a printed Editorial Report gets after Chromium has drawn it: bookmarks for its sections, and the name of a section that goes on over
a page, in the free middle of that page's foot (26 Dec 2026).

Both come from the page itself (its numbered section headings), so they follow the report whatever sections a company has. Chromium's own
outline lists every heading of every card, over a hundred; here it only says where each section's title landed. Nothing here changes the
report's words: the bookmarks repeat its section names, and so does the foot. If any of it fails, the PDF stays as Chromium printed it."""
from __future__ import annotations

import re
from pathlib import Path

# number, name, title, and how far (in points) the section's top rule stands above its title
SECTIONS_JS = """() => {
  const say = (e) => (e ? e.textContent : '').replace(/\\s+/g, ' ').trim(), out = [];
  const cover = document.querySelector('.er-headline'), first = [...document.querySelectorAll('.er-cover .er-eyebrow, .er-eyebrow')].find((e) => /^01\\b/.test(say(e)));
  if (cover) out.push({ name: say(first) || '01', title: say(cover), above: 0, cover: true });
  for (const h of document.querySelectorAll('.er-section-head')) {
    const t = h.querySelector('h2');
    out.push({ name: say(h.querySelector('.er-num')) + ' · ' + say(h.querySelector('.er-eyebrow')), title: say(t), above: (t.getBoundingClientRect().top - h.getBoundingClientRect().top) * 0.75 });
  }
  return out;
}"""

# one empty page for each page of the report, with the name in the middle of its foot; drawn by the same browser page, so in the report's fonts
FEET_JS = """(names) => {
  const style = document.createElement('style');
  style.textContent = '@page{size:A4;margin:0!important;background:none!important;@top-left{content:none!important;border:0!important}@top-right{content:none!important;border:0!important}@bottom-left{content:none!important;border:0!important}@bottom-right{content:none!important;border:0!important}}'
    + 'html,body{margin:0!important;padding:0!important;background:none!important}.er-foot-page{height:296.8mm;position:relative;break-after:page;overflow:hidden}.er-foot-page:last-child{break-after:auto}'
    + '.er-foot-page span{position:absolute;left:0;right:0;top:286.85mm;text-align:center;font:400 8pt Inter,sans-serif;color:#5B6B66}';
  const colour = getComputedStyle(document.querySelector('.er-root')).getPropertyValue('--er-faint').trim();
  document.body.append(style);      // last: the report's own style, which paints the page, stands in the body too
  for (const e of document.body.children) if (!/^(STYLE|SCRIPT)$/.test(e.tagName)) e.style.setProperty('display', 'none', 'important');   // hidden, not removed: the fonts live in there
  document.body.insertAdjacentHTML('beforeend', names.map(() => '<div class="er-foot-page"><span></span></div>').join(''));
  document.querySelectorAll('.er-foot-page span').forEach((s, i) => { s.textContent = names[i]; if (colour) s.style.color = colour; });
}"""

PRINT = {"prefer_css_page_size": True, "print_background": True, "tagged": True, "outline": True}


def _plain(text: str) -> str:
    return re.sub(r"[\W_]+", "", str(text)).lower()


def places(pdf: Path, sections: list[dict]) -> list[dict]:
    """Page (from 0) and height of each section, in order. Raises when a section cannot be found: a bookmark to the wrong place is worse than none."""
    from pypdf import PdfReader
    reader = PdfReader(str(pdf))
    flat: list = []

    def walk(items: list) -> None:
        for x in items:
            walk(x) if isinstance(x, list) else flat.append(x)
    walk(reader.outline)
    found, at = [], 0
    for s in sections:
        want = _plain(s["title"])
        while at < len(flat) and _plain(flat[at].title) != want:
            at += 1
        if at == len(flat):
            if s.get("cover"):      # the cover is the first page, whatever its headline's level
                found.append({"name": s["name"], "page": 0, "top": float(reader.pages[0].mediabox.height)})
                at = 0
                continue
            raise ValueError(f"section not found in the printed outline: {s['name']}")
        entry, at = flat[at], at + 1
        page = reader.get_destination_page_number(entry)
        height = float(reader.pages[page].mediabox.height)
        found.append({"name": s["name"], "page": page, "top": height if s.get("cover") else min(height, float(entry.top) + s["above"] + 6)})
    return found


def feet(found: list[dict], pages: int) -> list[str]:
    """The section each page begins in, for pages that begin in the middle of one; "" for a page that opens with a section's own heading.
    The cover's own pages need none: they carry no numbered heading to go on from."""
    out = []
    for p in range(pages):
        opens = [f for f in found if f["page"] == p]
        before = [f for f in found if f["page"] < p]
        on_top = bool(opens) and opens[0]["top"] > 842 - 21 * 72 / 25.4 - 12      # within the first line of the page's body
        out.append("" if on_top or not before or p == 0 else before[-1]["name"])
    return out


def by_page(found: list[dict], pdf: Path) -> list[str]:
    from pypdf import PdfReader
    return feet(found, len(PdfReader(str(pdf)).pages))


def finish(pdf: Path, found: list[dict], feet_pdf: Path | None = None) -> None:
    """Writes the bookmarks, and the feet when they were drawn, into the same file."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DecodedStreamObject, Fit, NameObject
    writer = PdfWriter(clone_from=str(pdf))
    if "/Outlines" in writer._root_object:
        del writer._root_object["/Outlines"]
    if feet_pdf:
        over = PdfReader(str(feet_pdf))
        if len(over.pages) != len(writer.pages):
            raise ValueError(f"{len(over.pages)} feet for {len(writer.pages)} pages")
        for page, foot in zip(writer.pages, over.pages):
            if (foot.extract_text() or "").strip():
                ink = DecodedStreamObject()       # page furniture, for a reader that reads the page aloud: not part of the text
                ink.set_data(b"/Artifact BMC\n" + foot.get_contents().get_data() + b"\nEMC\n")
                foot[NameObject("/Contents")] = ink
                page.merge_page(foot)
                page.compress_content_streams()
    for f in found:
        writer.add_outline_item(f["name"], f["page"], fit=Fit.xyz(left=0, top=round(f["top"], 1), zoom=None))
    writer.compress_identical_objects()      # the same font was written once a page: 3.6 MB, and 1.5 without
    part = pdf.with_suffix(".part")
    with part.open("wb") as out:
        writer.write(out)
    part.replace(pdf)
