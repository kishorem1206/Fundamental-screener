"""Faults of layout in a printed report, found by geometry. The eye still has to look: this finds what the eye tires of.

    uv run python -m scripts.report_ui.layout REPORT.pdf ... [--fill] [--map]

Per page: text under 7.9 pt, text outside the side margins or over the running head and foot, words printed over each other, a heading with
nothing under it at the foot of a page, a sign or "₹" parted from its figure or a date cut by a line's end, a page with little on it, half a page
left empty beside a long column. Per report: every bookmark must stand at its own section's number, and the feet must count the pages. `--fill`
also prints how far down each page is used, `--map` the headings of each page."""
from __future__ import annotations

import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

MM = 72 / 25.4
SIDE, HEAD, FOOT = 16 * MM, 20 * MM, 280.5 * MM
SMALLEST = 7.9


ONE_SIDED = .3      # of the page's height


def bookmarks(path: str, numbers: list[tuple[int, str, float]]) -> list[str]:
    """`numbers`: page, number and height of each section's own number as printed."""
    from pypdf import PdfReader
    reader = PdfReader(path)
    marks = [(reader.get_destination_page_number(o) + 1, o.title, float(o.top or 0)) for o in reader.outline if not isinstance(o, list)]
    out = [] if marks else ["no bookmarks"]
    if marks and (marks[0][0], marks[0][1][:2]) != (1, "01"):
        out.append(f"first bookmark is not the cover: {marks[0]}")
    if [m[1][:2] for m in marks[1:]] != [n[1] for n in numbers] and marks:
        out.append(f"bookmarks {[m[1][:2] for m in marks]}, sections printed {['01'] + [n[1] for n in numbers]}")
    for m, n in zip(marks[1:], numbers):
        if m[0] != n[0] or not 0 <= m[2] - (842 - n[2]) <= 40:
            out.append(f"bookmark {m[1]} goes to p{m[0]} at {m[2]:.0f}, its section stands on p{n[0]} at {842 - n[2]:.0f}")
    return out


def one_sided(page, body: list[dict]) -> float:
    """The longest run down the page, as a share of its height, with one half used and the other empty."""
    mid, step = page.width / 2, 6
    marks = [(w["x0"], w["x1"], w["top"], w["bottom"]) for w in body] + [(r["x0"], r["x1"], r["top"], r["bottom"]) for r in page.rects + page.curves + page.lines if HEAD < r["top"] and r["bottom"] < FOOT and r["width"] < page.width * .95]
    best = run = 0.0
    side, y = "", HEAD
    empty = 0
    while y < FOOT:
        here = [m for m in marks if m[2] < y + step and m[3] > y]
        left, right = any(m[0] < mid - 12 for m in here), any(m[1] > mid + 12 for m in here)
        now = "" if left == right else "L" if left else "R"
        if now and now == side:
            run, empty = run + step + empty, 0
        elif now:
            side, run, empty = now, step, 0
        elif left and right:
            side, run, empty = "", 0, 0
        else:
            empty += step        # the space between two lines
            if empty > 30:
                side, run, empty = "", 0, 0
        best, y = max(best, run), y + step
    return best / (FOOT - HEAD)


def check(path: str) -> dict:
    import logging

    import pdfplumber
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    faults, sizes, used, numbers, heads, waiting = [], {}, [], [], [], ""
    with pdfplumber.open(path) as pdf:
        n = len(pdf.pages)
        for i, page in enumerate(pdf.pages, 1):
            if (round(page.width), round(page.height)) not in {(595, 842), (595, 841), (596, 842)}:
                faults.append(f"p{i} not A4: {page.width} x {page.height}")
            chars = [c for c in page.chars if c["text"].strip()]
            for c in (c for c in chars if c["upright"]):
                sizes[round(c["size"] * 2) / 2] = sizes.get(round(c["size"] * 2) / 2, 0) + 1
            words = page.extract_words(extra_attrs=["size", "fontname", "upright"], use_text_flow=True, keep_blank_chars=False)
            body = [w for w in words if (i == 1 or w["top"] > HEAD) and w["bottom"] < FOOT]
            small = [w["text"] for w in body if (w["size"] if w["upright"] else w["x1"] - w["x0"]) < (SMALLEST if w["upright"] else 6)]
            if small:
                faults.append(f"p{i} text under {SMALLEST} pt: {' '.join(small[:8])}")
            slanted = {round(c["x1"], 1) for c in chars if c["upright"] and c["matrix"][2]}
            for w in words:
                lean = w["size"] * .25 if round(w["x1"], 1) in slanted else 0   # a slanted letter's box is wider than its ink
                if w["x0"] < SIDE - 1.5 or w["x1"] - lean > page.width - SIDE + 1.5:
                    faults.append(f"p{i} outside the margin: {w['text']} ({w['x0']:.0f}-{w['x1']:.0f})")
            # a word's own box is taller than its letters: only the middle half of each is compared
            box = [(w["x0"], w["x1"] - (w["size"] * .3 if round(w["x1"], 1) in slanted else 0), w["top"] + (w["bottom"] - w["top"]) * .3, w["bottom"] - (w["bottom"] - w["top"]) * .25, w["text"]) for w in body if w["upright"]]
            box.sort(key=lambda b: b[2])
            for a in range(len(box)):
                for b in range(a + 1, len(box)):
                    if box[b][2] >= box[a][3]:
                        break
                    if min(box[a][1], box[b][1]) - max(box[a][0], box[b][0]) > 1.2:
                        faults.append(f"p{i} printed over each other: {box[a][4]} / {box[b][4]}")
            last = max((w["bottom"] for w in body), default=0)
            for a, b in zip(body, body[1:]):
                if a["text"][-1:] in "−₹~" and a["upright"] and b["upright"] and b["top"] > a["bottom"] - 2 and b["text"][:1] in "₹0123456789":
                    faults.append(f"p{i} parted from its figure: {a['text']} / {b['text']}")
                elif re.search(r"\b(19|20)\d\d-([01]\d-)?$", a["text"]) and b["top"] > a["bottom"] - 2 and re.match(r"\d\d", b["text"]):
                    faults.append(f"p{i} a date in two: {a['text']} / {b['text']}")
            first = min((w for w in body), key=lambda w: w["top"], default=None)
            if waiting and not (first and any(abs(w["top"] - first["top"]) < 40 and w["size"] > 28 and re.fullmatch(r"\d\d", w["text"]) for w in body)):
                faults.append(waiting)       # not a fault when the next page opens with another section: this one has nothing under its heading
            waiting = ""
            number = [w for w in body if w["size"] > 28 and re.fullmatch(r"\d\d", w["text"]) and i > 1 and w["x0"] < SIDE + 5]
            numbers += [(i, w["text"], w["top"]) for w in number]
            if number and i != n and all(w["x0"] > number[-1]["x1"] for w in body if w["top"] > number[-1]["top"] - 4 and w is not number[-1]):
                waiting = f"p{i} heading alone at the foot: section {number[-1]['text']}"
            foot_count = " ".join(w["text"] for w in words if w["top"] > FOOT and w["x0"] > page.width - 110)
            if re.sub(r"\s", "", foot_count) != f"{i}/{n}":
                faults.append(f"p{i} foot says {foot_count!r}")
            if i > 1 and (lone := one_sided(page, body)) > ONE_SIDED:
                faults.append(f"p{i} one half empty beside the other for {lone:.0%} of the page")
            line: dict[int, list] = {}
            for w in body:
                if "Serif" in w["fontname"] and "It" not in w["fontname"] and w["size"] >= 11.4 and w["size"] < 28:
                    line.setdefault(round(w["top"] / 3), []).append(w)
            heads.append([" ".join(w["text"] for w in ws) for _, ws in sorted(line.items())])
            share = (last - HEAD) / (FOOT - HEAD)
            used.append(round(share * 100))
            lines = [r for r in page.rects + page.lines + page.curves if r["width"] > 100 and r["height"] < 2 and last + 22 < r["top"] < FOOT]
            if lines and i not in (1, n):
                faults.append(f"p{i} a line alone at the foot: {lines[0]['top'] - last:.0f} pt under the last word")
            if share < .3 and i != n:
                faults.append(f"p{i} nearly empty: used to {share:.0%}")
            if body and i != n:
                foot = [w for w in body if w["bottom"] > last - 18]    # the last two lines: a heading alone has nothing but heading above it
                if all("Serif" in w["fontname"] and "It" not in w["fontname"] and (w["size"] > 12.2 or w["size"] > 11.4 and w["size"] < 12) for w in foot):
                    faults.append(f"p{i} heading alone at the foot: {' '.join(w['text'] for w in foot)}")
    faults += bookmarks(path, numbers)
    return {"name": Path(path).stem, "pages": n, "faults": faults, "sizes": dict(sorted(sizes.items())), "used": used, "heads": heads}


def main(argv: list[str]) -> int:
    fill = "--fill" in argv
    with ProcessPoolExecutor(8) as pool:
        found = list(pool.map(check, [a for a in argv if not a.startswith("--")]))
    for r in found:
        print(f"{r['name']}: {r['pages']} pages, {len(r['faults'])} faults" + (f", used {r['used']}" if fill else ""))
        for f in r["faults"][:14]:
            print("   ", f)
        if "--map" in argv:
            for i, (h, u) in enumerate(zip(r["heads"], r["used"]), 1):
                print(f"    p{i} ({u}%): {' | '.join(h) or 'goes on'}")
    print(f"{sum(not r['faults'] for r in found)} of {len(found)} without a fault")
    return int(any(r["faults"] for r in found))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
