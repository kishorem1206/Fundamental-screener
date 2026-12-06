"""Plan 1g gate: the company-KPI reader against the verified gold set (tests/gold/company_kpis/).

    cd backend && uv run python scripts/gates/company_kpi_gate.py --pdfs reports/baseline/2026-12-05/gold_docs \
        --out reports/baseline/2026-12-05/pilot_1g [--gemini]

Runs the real extract.read_pdf + extract.clean (Claude mode) on the archived filings; no database. An entry
counts only when a KEPT row has the exact value, on the gold page, with the gold period (after normalising
"Q4 FY26" / "Q4FY2026" / quarter-end dates). Ranges and guidance are looked for in kept plans (the quote must
print every number, on the gold page). --gemini also runs today's Gemini reader, for comparison only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.company_kpis import extract, pages  # noqa: E402
from app.config import config  # noqa: E402
from app.llm import client as llm  # noqa: E402

GOLD = Path(__file__).resolve().parents[2] / "tests/gold/company_kpis"
FILES = {"MARUTI": ("MARUTI_IP_2026-04-28.pdf", "Automobile and Auto Components"),
         "HINDUNILVR": ("HINDUNILVR_IP_2026-09-09.pdf", "Fast Moving Consumer Goods"),
         "INFY": ("INFY_OUTCOME_2026-07-23.pdf", "Information Technology")}
_QUARTER_END = {3: ("Q4", 0), 6: ("Q1", 1), 9: ("Q2", 1), 12: ("Q3", 1)}
_MONTHS = {m: i for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}


def period(raw: str) -> tuple | str:
    s = str(raw).upper().replace("’", "'").replace(" ", "")
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m and int(m[2]) in _QUARTER_END and int(m[3]) >= 28:          # a quarter end; other dates are snapshots
        q, add = _QUARTER_END[int(m[2])]
        return (q, int(m[1]) + add)
    if m:
        return ("DATE", s)
    m = re.search(r"(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*\D{0,4}(\d{2,4})(?!\d)", s)
    if m and "FY" not in s and not re.search(r"Q[1-4]", s):
        four = re.search(r"(20\d{2})", s)
        y = int(four[1]) if four else (int(m[2]) if len(m[2]) == 4 else 2000 + int(m[2]))
        mo = _MONTHS[m[1]]
        if mo in _QUARTER_END:
            q, add = _QUARTER_END[mo]
            return (q, y + add)
    bare = re.fullmatch(r"([QH])([1-4])'?(\d{2}|\d{4})", s)
    if bare:
        return (f"{bare[1]}{bare[2]}", int(bare[3]) if len(bare[3]) == 4 else 2000 + int(bare[3]))
    fy = re.search(r"FY'?(\d{4}|\d{2})(?:-(\d{2}))?", s) or re.search(r"(20\d{2})-(\d{2})(?!\d)", s)
    if not fy:
        return s
    year = int(fy[2]) + 2000 if fy[2] else (int(fy[1]) if len(fy[1]) == 4 else 2000 + int(fy[1]))
    kind = next((k for k, pat in (("Q", r"Q([1-4])"), ("H", r"H([12])"), ("9M", r"9M")) if re.search(pat, s)), "FY")
    if kind in ("Q", "H"):
        kind = f"{kind}{re.search(r'[QH]([1-4])', s)[1]}"
    return (kind, year)


def _number(v) -> float | None:
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def score(gold: dict, kept: list[dict], plans: list[dict]) -> dict:
    value, page, want = gold["value"], gold["page"], period(gold["period"])
    n = _number(value)
    if n is not None:
        on_page = [k for k in kept if abs(k["value"] - n) < 1e-9 and k["page"] == page]
        hit = [k for k in on_page if period(k["period"]) == want]
        if hit:
            return {"status": "FOUND", "rows": hit[:2]}
        if on_page:
            return {"status": "WRONG_PERIOD", "rows": on_page[:3]}
        elsewhere = [k for k in kept if abs(k["value"] - n) < 1e-9]
        right = [k for k in elsewhere if period(k["period"]) == want]
        if right:
            return {"status": "FOUND_OTHER_PAGE", "rows": right[:2]}
        return {"status": "MISSING", "same_value_elsewhere": elsewhere[:3]}
    numbers = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(value))]
    quoted = [p for p in plans if p["page"] == page and all(x in extract.numbers_on(p["quote"]) for x in numbers)]
    if quoted:
        return {"status": "FOUND_IN_PLAN", "plans": quoted[:2]}
    rows = [k for k in kept if k["page"] == page and k["value"] in numbers]
    return {"status": "PARTIAL" if rows else "MISSING", "rows": rows[:3]}


def in_scope(symbol: str) -> list[dict]:
    """Gold entries the extractor is meant to capture (entries marked in_extractor_scope: false are left out)."""
    return [g for g in yaml.safe_load((GOLD / f"{symbol}.yaml").read_text())["kpis"] if g.get("in_extractor_scope", True)]


def rescore(path: Path) -> None:
    """Score a saved results.json against the current gold set, with no model calls."""
    for reader, by_symbol in json.loads(path.read_text()).items():
        total = found = 0
        for symbol, r in by_symbol.items():
            for g in in_scope(symbol):
                s = score(g, r["kept_rows"], r["kept_plans"])
                ok = s["status"] in ("FOUND", "FOUND_IN_PLAN", "FOUND_OTHER_PAGE")
                total, found = total + 1, found + ok
                if not ok:
                    print(f"  [{reader}] {symbol} {s['status']} {g['kpi']} gold {g['value']} {g['period']} p{g['page']}")
        print(f"[{reader}] {found}/{total} in-scope gold entries found ({100 * found / total:.0f}%)")


def run(reader: str, pdfs: Path) -> dict:
    out: dict = {}
    for symbol, (name, sector) in FILES.items():
        pdf = (pdfs / name).read_bytes()
        all_pages = pages.read_pages(pdf)
        costs: list = []
        llm.call_observers.append(costs.append)
        t = time.monotonic()
        try:
            if reader == "gemini" and len(pdf) > 18_000_000:
                raise RuntimeError("over Gemini's 18 MB inline limit (production skips this filing)")
            raw = extract.read_pdf(pdf, sector, model=config.company_kpi_model if reader == "gemini" else None)
            kept, plans, rejected = extract.clean(raw, all_pages)
            error = None
        except Exception as e:  # noqa: BLE001
            raw, kept, plans, rejected, error = {}, [], [], 0, f"{type(e).__name__}: {e}"[:300]
        finally:
            llm.call_observers.remove(costs.append)
        golds = in_scope(symbol)
        scored = [{"kpi": g["kpi"], "gold": g["value"], "period": g["period"], "page": g["page"], **score(g, kept, plans)} for g in golds]
        out[symbol] = {"error": error, "elapsed_s": round(time.monotonic() - t, 1), "pages": len(all_pages), "pages_read": raw.get("pages_read"),
                       "kept": len(kept), "plans": len(plans), "rejected": rejected, "scores": scored,
                       "cost_usd": round(sum(c.cost_usd or 0 for c in costs), 4), "calls": [(c.model, c.input_tokens, c.cache_read_tokens, c.cache_write_tokens, c.output_tokens, c.elapsed_s, c.failure_kind) for c in costs],
                       "kept_rows": kept, "kept_plans": plans, "raw": raw}
        found = sum(s["status"] in ("FOUND", "FOUND_IN_PLAN", "FOUND_OTHER_PAGE") for s in scored)
        print(f"[{reader}] {symbol}: {found}/{len(scored)} found, kept {len(kept)} figures + {len(plans)} plans, rejected {rejected}, "
              f"{out[symbol]['elapsed_s']} s, ${out[symbol]['cost_usd']} {error or ''}", flush=True)
        for s in scored:
            print(f"    {s['status']:<13} {s['kpi']:<34} gold {s['gold']} {s['period']} p{s['page']}", flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdfs")
    ap.add_argument("--out")
    ap.add_argument("--rescore", help="a saved results.json: score it again, no model calls")
    ap.add_argument("--gemini", action="store_true")
    ap.add_argument("--tier", default="reasoning", choices=("reasoning", "fast"), help="fast = Haiku (comparison)")
    args = ap.parse_args()
    if args.rescore:
        return rescore(Path(args.rescore))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    config.llm_primary = "claude"
    extract.CLAUDE_TIER = args.tier
    results = {"claude": run("claude", Path(args.pdfs))}
    if args.gemini and config.gemini_api_key:
        results["gemini"] = run("gemini", Path(args.pdfs))
    (out_dir / "results.json").write_text(json.dumps(results, indent=1, default=str))
    print("TOTAL claude $", round(sum(r["cost_usd"] for r in results["claude"].values()), 4))


if __name__ == "__main__":
    main()
