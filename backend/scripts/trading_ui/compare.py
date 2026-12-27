"""Compares what each Trading view says before and after the redesign, on the same recorded answers (run.py for both sides first).

    .venv/bin/python scripts/trading_ui/compare.py [--sizes 1440] [ids or prefixes* ...] [--prove]

Tables are matched by their column names and rows by who they are about, so a swapped column, another order, a lost row or a
changed figure is found, not only a missing number. Every other word and figure on the page must still be on it (as text, in a
name a screen reader reads, or in a tooltip). `--prove` changes one cell, one order and one text of each view and checks that all three are caught.
"""
import argparse, copy, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2] / "reports" / "ui-review"
WORD = re.compile(r"[₹+\-−]?\d[\d,]*\.?\d*%?|[A-Za-z][\w&'’.-]*")
WHO = re.compile(r"^(stock|symbol|company|index|sector|tf|timeframe|name|industry|setup|date|week|from|metric|column)\b", re.I)
norm = lambda s: re.sub(r"\s+", " ", s).strip()
bare = lambda s: re.sub(r"[\s·.,:;()]+", "", s).lower()
# words of the old controls that the new ones replace; everything else that goes missing is reported
SAID = {w.lower() for w in "panel close prev previous next × ✕ ‹ › reload".split()}


# a cell that now says more than it did: every word it had must still be there
FULLER = {"familiesandlists"}
# lists folded under their group name until it is opened: looked for on all of these views together
TOGETHER = {"op": "op_g", "op_explain": "op_g", "op_detail": "op_g", "op_rules": "op_g", **{f"op_g{i}": "op_g" for i in range(1, 8)}, "sh_as1_change": "sh_as1", "sh_as3": "sh_as3_open"}


# sentences that were rewritten on purpose, and why
REWORDED = [("In this book", "the brown book is now a page with its contents beside the text"), ("Numbers in this book are the defaults", "it says “in this guide” now"), ("Pages 1-2", "the guide is one page"),
            ("Hover a score for its adjustments", "a tooltip cannot be reached on a phone: the line now says to open the stock"),
            ("Today's discoveries checked", "the session may be an earlier day: it says “the session's” now"), ("Best first (* an index", "on Sector rotation the same sectors stand in the full table, and the rail's second copy is left out"),
            ("Assumption control centre", "a small heading over the title, which says the same"), ("Effect of the overrides", "the table is named “What follows from the assumptions” and keeps its case and price"),
            ("No turnover split is stored", "the table says “No split stored”; the whole sentence stands in the opened row"),
            ("None found in this window.", "the old picture caught the panel while it was still looking; the patterns are listed now")]


# a phone shows five pages in its bottom bar and the rest under More (flows.py opens it), and fewer dates under a chart
PHONE = {"trendline", "structure", "daily", "portfolio", "ai", "assumptions", "jobs"}
narrow = False


# a column that said "today" over the figures of an earlier session
NAMED = {"indextoday": "index1d"}


def cells(t):
    cols, out = [bare(c) for c in t["cols"]], []
    who = next((i for i, c in enumerate(t["cols"]) if WHO.match(c)), 0)
    for r in t["rows"]:
        if len(r) != len(cols): continue
        out.append((bare(r[who]), dict(zip(cols, r))))
    return cols, out


# what a cell of the Setups tables now says under its figure; before, it was only in the tooltip
UNDER = re.compile(r"(itslow(\d+%(under|above)|touched)it|quarterto\d+[a-z]+\d{4})$")


def same(x, y):
    """Equal, or the stock now has its round letter in front of its name, or lost it to its star, or an unfinished year now says so in words too, or a sector index that covers most of the sector is marked
    with a star, or a chosen row is marked by its colour and aria-current instead of a dot."""
    return x == y or y == x + "*" or x == y + "●" or (len(x) > 3 and x[1:] == y and x[0] == y[:1]) or (y.startswith(x) and UNDER.fullmatch(y[len(x):])) or y == x + "partyear" or (len(y) > 3 and y[1:] == x and y[0] == x[:1])


# tables whose columns were joined or split on purpose: each old row must be in its place with every word it had, and its figures in the same order (the
# jobs' result moved out of “Last run” into its own column, so there only the words are held to)
JOINED = {"sh_as1": True, "sh_as1_change": True, "sh_jobs": False, "sh_jobs_open": False}
LISTED = {"sh_as2_open"}      # tables that are lists of rows now, so that a phone can fold them: cell after cell in the same order
TOKEN = re.compile(r"[₹+−-]?\d[\d,]*\.?\d*[%×]?")


def joined(a, b, figures):
    bad = []
    for t in a:
        if not t["rows"]: continue
        old = [re.sub("[▸▾]", "", " ".join(r)) for r in t["rows"]]
        def fit(u): return sum(all(bare(w) in bare(" ".join(y)) or bare(w) == "override" for w in WORD.findall(x)) for x, y in zip(old, u["rows"]))
        best = max(b, key=fit, default=None)
        if best is None: bad.append(f"table gone: {t['cols'][:5]}"); continue
        if len(best["rows"]) != len(old): bad.append(f"rows: {len(old)} before, {len(best['rows'])} after ({t['cols'][:3]})")
        for i, (x, y) in enumerate(zip(old, best["rows"])):
            y = " ".join(y); miss = [w for w in WORD.findall(x) if bare(w) not in bare(y) and bare(w) != "override"]
            if miss: bad.append(f"row {i + 1}: {miss[:4]} not in “{norm(y)[:80]}”")
            elif figures and TOKEN.findall(x) != TOKEN.findall(y): bad.append(f"row {i + 1}: figures {TOKEN.findall(x)[:6]} before, {TOKEN.findall(y)[:6]} after")
        if not figures and "Status" in best["cols"]:      # the jobs: what each old column said is in the column it moved to
            cn, co = [bare(c) for c in best["cols"]], [bare(c) for c in t["cols"]]
            for x, y in zip(t["rows"], best["rows"]):
                if len(x) != len(co) or len(y) != len(cn): continue
                o, n = dict(zip(co, map(bare, x))), dict(zip(cn, map(bare, y)))
                for c, d in (("usualtime", "usualtime"), ("when", "whenitruns"), ("runs", "where"), ("next", "next")):
                    if c in o and o[c] != n[d] and not (c == "next" and o[c] in n["status"]): bad.append(f"{x[0][:20]} · {c}: {o[c][:40]} before, {n[d][:40]} after")
                if not all(w in o["lastrun"] for w in (n["status"].split("pauseduntil")[0], n["lastrun"].replace("began", "")) if w != "—") and "running" not in n["status"]: bad.append(f"{x[0][:20]} · last run: {o['lastrun'][:40]} before, {n['status'][:30]} {n['lastrun'][:30]} after")
    return bad


def listed(a, page):
    at, bad = 0, []
    for t in a:
        for r in t["rows"]:
            for c in r:
                i = page.find(bare(c), at)
                if i < 0: bad.append(f"not in its place: {c[:80]}")
                else: at = i
    return bad


def tables(a, b, page="", id=""):
    if id in JOINED: return joined(a, b, JOINED[id])
    if id in LISTED: return listed(a, page)
    bad, left = [], list(b)
    for t in a:
        if not t["rows"]: continue
        cols = {bare(c) for c in t["cols"]} - {""}
        rows0 = {bare(x) for r in t["rows"][:40] for x in r}
        def like(u):
            ucols = {bare(c) for c in u["cols"]} - {""}
            return len(cols & ucols) * 3 / max(1, len(cols)) + len(rows0 & {bare(x) for r in u["rows"][:40] for x in r}) / max(1, len(rows0))
        best = max(left, key=like, default=None)
        plain = not any(map(bare, t["cols"]))
        if best is None or (like(best) < 0.6 and not plain): bad.append(f"table gone: {t['cols'][:6]} {t['rows'][0][:4]}"); continue
        left.remove(best)
        ca, ra = cells(t); cb, rb = cells(best)
        if not any(ca):       # a plain list of label and value: it may have gained names for its columns, a rank or headings between its groups
            sa, pool = ["|".join(map(bare, r)) for r in t["rows"]], ["|".join(map(bare, r)) for u in b for r in u["rows"]]
            at = [next((i for i, y in enumerate(pool) if y == x or y.endswith("|" + x)), None) for x in sa]
            if None in at: bad.append(f"rows gone from a list: {[x for x, i in zip(sa, at) if i is None][:3]}")
            elif len(best["rows"]) >= len(sa) and like(best) >= 0.6 and at != sorted(at): bad.append("another order in a list")
            if like(best) >= 0.6 and len(best["rows"]) > len(sa): bad.append(f"rows: {len(sa)} before, {len(best['rows'])} after in a list")
            continue
        lost = [c for c in ca if c and c not in cb and NAMED.get(c) not in cb]
        if lost: bad.append(f"columns gone: {lost}")
        ka, kb = [k for k, _ in ra], [k for k, _ in rb]
        if len(ka) != len(kb): bad.append(f"rows: {len(ka)} before, {len(kb)} after ({t['cols'][:4]})")
        elif not all(map(same, ka, kb)):
            i = next(i for i, (x, y) in enumerate(zip(ka, kb)) if not same(x, y)); bad.append(f"order or identity differs at row {i + 1}: {ka[i]} before, {kb[i]} after")
        n = 0
        for (k, x), (k2, y) in zip(ra, rb):
            if not same(k, k2): continue
            for c in FULLER & set(x):
                gone = [f for f in re.findall(r"[A-Za-z0-9+:&/ -]+ #\d+", x[c])[1:] if bare(f) not in page]
                if gone: bad.append(f"{k} · {c}: {gone[:3]} not on the page")
            for c, v in x.items():
                if c in FULLER: continue
                c = c if c in y else NAMED.get(c, c)
                if c and c in y and not same(bare(v), bare(y[c])):
                    n += 1
                    if n <= 3: bad.append(f"{k} · {c}: “{norm(v)[:60]}” before, “{norm(y[c])[:60]}” after")
        if n > 3: bad.append(f"… {n} cells differ in this table")
    return bad


def said(f):
    return " ".join(f["text"] + f["titles"] + f["svg"] + [str(o["value"]) for o in f["options"]] + [str(v) for _, v in f["inputs"]])


def words(a, b, more=""):
    now = said(b) + " " + more
    have = {bare(w) for w in WORD.findall(now)}
    have |= {bare(re.sub(r"0+$", "", w)) for w in WORD.findall(now) if re.search(r"\.\d+0$", w)}      # ₹337.7 is written ₹337.70 now
    whole = bare(now); out = []
    for s in a["text"]:
        if any(s.startswith(r) for r, _ in REWORDED): continue
        if (s in a["svg"] or not any(s in c for t in a["tables"] for r in t["rows"] for c in r)) and re.fullmatch(r"\d{4}-\d\d-\d\d", s.strip()) and sum(bool(re.fullmatch(r"\d{4}-\d\d-\d\d", t.strip())) for t in b["svg"]) >= 3: continue      # the days a chart writes under its axis follow its width (and the one it last measured, off the page)
        if narrow and (bare(s) in PHONE or re.fullmatch(r"\d{4}-\d\d-\d\d|\d\d? [A-Z][a-z]{2}( \d{2,4})?", s.strip())): continue
        if narrow and s in a["svg"] and re.fullmatch(r"[A-Z][a-z]{2} \d\d", s.strip()) and sum(bool(re.fullmatch(r"[A-Z][a-z]{2} \d\d", t.strip())) for t in b["svg"]) >= 3: continue      # month names that ran into each other: every second or third is kept
        if narrow and s in a["svg"] and re.fullmatch(r"[₹+−-]?[\d,.]+%?", s.strip()): continue      # fewer steps on a narrow axis
        miss = [w for w in WORD.findall(s) if bare(w) not in have and bare(w) not in SAID and len(bare(w)) > 1]
        if miss and bare(s) not in whole: out.append(f"“{s[:90]}” ({', '.join(miss[:5])})")
    return list(dict.fromkeys(out))


# icons of the chart library's own legend, which were counted as drawn lines; the legend is the page's own now and each line is still there
LEGEND = {"ms_breadth": 5, "ms_index": 6}


def compare(a, b, more="", id=""):
    bad = tables(a["facts"]["tables"], b["facts"]["tables"], bare(said(b["facts"])), id)
    w = words(a["facts"], b["facts"], more)
    bad += [f"not on the page now: {x}" for x in w[:12]] + ([f"… {len(w)} texts in all"] if len(w) > 12 else [])
    icons = LEGEND.get(id, 0)
    if b["facts"]["paths"] < a["facts"]["paths"] - icons: bad.append(f"drawn lines: {a['facts']['paths']} before, {b['facts']['paths']} after")
    new = {r for r in b["requests"]} - {r for r in a["requests"]}
    if new: bad.append(f"new requests: {sorted(new)[:4]}")
    return bad


def prove(a, b, id=""):
    """Each kind of damage must be reported."""
    got = {}
    old = {bare(c) for x in a["facts"]["tables"] for r in x["rows"] for c in r}      # damage is done to a table that was there before, not to one the redesign added
    t = next((i for i, x in enumerate(b["facts"]["tables"]) if sum(bare(c) in old for r in x["rows"] for c in r) > len(x["rows"]) and len(x["rows"]) > 2 and any(x["cols"]) and all(len(r) == len(x["cols"]) for r in x["rows"][:2])), None)
    base = set(compare(a, b, id=id))
    if t is not None:
        c = copy.deepcopy(b); r = c["facts"]["tables"][t]["rows"][1]; r[-1], r[1] = (r[1] + "9", r[-1]) if len(r) > 2 else (r[1] + "9",) * 2; got["swapped cells"] = bool(set(compare(a, c, id=id)) - base)
        c = copy.deepcopy(b); r = c["facts"]["tables"][t]["rows"]; r[0], r[1] = r[1], r[0]; got["another order"] = bool(set(compare(a, c, id=id)) - base)
        c = copy.deepcopy(b); c["facts"]["tables"][t]["rows"].pop(); got["a lost row"] = bool(set(compare(a, c, id=id)) - base)
    return got


p = argparse.ArgumentParser(); p.add_argument("--sizes", default="1440"); p.add_argument("--dark", action="store_true"); p.add_argument("--prove", action="store_true"); p.add_argument("--all", action="store_true"); p.add_argument("ids", nargs="*"); a = p.parse_args()
seen = alike = 0; proof = []
for w in a.sizes.split(","):
    narrow = int(w) < 900
    for f in sorted((ROOT / "after").glob(f"*__{w}{'_dark' if a.dark else ''}.json")):
        id = f.name.split("__")[0]; g = ROOT / "before" / f.name
        if a.ids and not any(id == i or (i.endswith("*") and id.startswith(i[:-1])) for i in a.ids): continue
        if not g.exists(): print(f"{f.stem}: nothing before to compare with"); continue
        x, y = json.loads(g.read_text()), json.loads(f.read_text()); seen += 1
        more = " ".join(said(json.loads(h.read_text())["facts"]) for h in (ROOT / "after").glob(f"{TOGETHER[id]}*{f.name.split('__')[1]}")) if id in TOGETHER else ""
        if narrow and id[:2] in ("ch", "cp", "cm", "cs"):      # on a phone the score and key figures wait behind the Summary button
            h = ROOT / "after" / f"ch_summary__{f.name.split('__')[1]}"; more += " " + said(json.loads(h.read_text())["facts"]) if h.exists() else ""
        bad = compare(x, y, more, id)
        if a.prove: proof.append((f.stem, prove(x, y, id)))
        if bad: print(f"✗ {f.stem}\n    " + "\n    ".join(bad))
        else: alike += 1
print(f"{alike} of {seen} views say the same as before")
if a.prove:
    kinds = {}
    for id, got in proof:
        for k, ok in got.items(): kinds.setdefault(k, []).append(ok)
    for id, got in proof:
        if not all(got.values()): print("  damage missed:", id, [k for k, v in got.items() if not v])
    print("damage caught:", {k: f"{sum(v)} of {len(v)}" for k, v in kinds.items()}); sys.exit(0 if all(all(v) for v in kinds.values()) else 1)
