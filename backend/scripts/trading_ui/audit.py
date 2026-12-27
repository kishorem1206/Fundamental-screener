"""Lists the layout faults run.py found and, where it was given axe, the accessibility faults, grouped by what they are.

    .venv/bin/python scripts/trading_ui/audit.py [--sizes 1440,400] [--themes light,dark] [--max 25] [ids or prefixes* ...]
"""
import argparse, collections, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2] / "reports" / "ui-review" / "after"
p = argparse.ArgumentParser(); p.add_argument("--sizes", default="1440,400"); p.add_argument("--themes", default="light,dark"); p.add_argument("--max", type=int, default=25); p.add_argument("--axe", action="store_true"); p.add_argument("ids", nargs="*"); a = p.parse_args()
got, n = collections.defaultdict(lambda: collections.defaultdict(list)), 0
for w in a.sizes.split(","):
    for t in a.themes.split(","):
        for f in sorted(ROOT.glob(f"*__{w}{'_dark' if t == 'dark' else ''}.json")):
            id = f.name.split("__")[0]
            if id.startswith("other_") or a.ids and not any(id == i or (i.endswith("*") and id.startswith(i[:-1])) for i in a.ids): continue
            d = json.loads(f.read_text()); n += 1
            if a.axe:
                for v in d.get("axe") or []:
                    for sel, why, html in v["nodes"]: got[f"{v['id']} ({v['impact']})"][re.sub(r"\d+", "#", re.sub(r'"[^"]*"', '""', why))[:120] + " | " + re.sub(r"\s+", " ", html)[:110]].append(f.stem)
                continue
            l = d["layout"]
            if l["pageOverflow"]: got["page wider than the window"][str(l["pageOverflow"])].append(f.stem)
            for k in ("clipped", "covered", "nested", "tiny", "small"):
                for x in l[k]: got[k][re.sub(r"\([\d/]+\)", "", x)].append(f.stem)
            for e in d["errors"]: got["console"][e[:120]].append(f.stem)
print(n, "views read")
for k, v in got.items():
    print(f"\n{k}: {len(v)} kinds, {len({s for x in v.values() for s in x})} views")
    for x, s in sorted(v.items(), key=lambda e: -len(e[1]))[: a.max]: print(f"  {len(s):4} {x}   [{', '.join(s[:2])}]")
