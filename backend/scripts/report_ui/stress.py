"""Copies of a frozen report with too little, too much or too long in them, to see how the page holds.

    uv run python -m scripts.report_ui.stress NAME.json OUT_DIR

Then compare the two designs on them (`parity compare`) and look for faults (`layout`). The copies are made up: they are for the layout only."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

LONG = "Shree Bhavani Mahalakshmi Precision Engineering, Shipbuilding and Allied Defence Industries (Coimbatore) Limited"


def _part(p: dict, key: str) -> dict:
    return next((v for k, v in p["bundle"].items() if k.startswith(key) and "?" not in k and isinstance(v, dict)), {})


def _context(p: dict) -> dict:
    return next((v for k, v in p["bundle"].items() if "research-context" in k), None) or {}


def _announcements(p: dict, n: int) -> None:
    ctx = _context(p)
    text = ["Appointment of Mr Example Name as Additional Director of the company with effect from the date of the meeting", "Resignation of Director/KMP/SMP",
            "Re-appointment of the statutory auditors for a second term of five years, subject to the approval of the members at the next general meeting of the company"]
    days = [f"2026-{12 - i // 2:02d}-{25 - i:02d}" for i in range(n)]
    ctx["deals"] = [{"date": d, "kind": "Acquisition", "text": text[i % 3]} for i, d in enumerate(days)]
    if ctx.get("governance"):
        ctx["governance"]["changes"] = [{"date": d, "kind": "Change in Directors", "text": text[i % 3], "url": None} for i, d in enumerate(days)]


def _peers(p: dict, n: int) -> None:
    peers = p["analysis"]["peers"]
    have = peers["peers"]
    if not have:
        return
    out = []
    for i in range(n):
        row = copy.deepcopy(have[i % len(have)])
        if i >= len(have):
            row.update(stock_id=f"NSE:PEER{i}", symbol=f"PEERNAME{i}", company_name=f"{row['company_name']} (copy {i})")
            row.update({k: round(row[k] * (1 + i / 25), 2) for k in ("revenue_cagr_3y", "roce", "pe_ratio") if row.get(k) is not None})
        out.append(row)
    peers["peers"], peers["peer_count"] = out, n


def variants(payload: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}

    def new(name: str) -> dict:
        out[name] = copy.deepcopy(payload)
        return out[name]

    empty = new("no_data")      # nothing but the analysis itself: every other source silent
    empty["bundle"] = {k: None for k in empty["bundle"]}
    empty["analysis"].update(ai_analysis=None, risks=[], catalysts=[])
    empty["analysis"]["peers"] = {**(empty["analysis"].get("peers") or {}), "peers": [], "peer_count": 0, "pe_benchmark": None, "sector_medians": {}, "company_ranks": {}}
    one = new("one_acquisition")
    _context(one)["deals"] = (_context(one).get("deals") or [{"date": "2026-05-12", "kind": "Acquisition", "text": "Informed NSE about an acquisition"}])[:1]
    for n in (5, 15):
        _announcements(new(f"announcements_{n}"), n)
    named = new("long_names")
    named["analysis"]["company_info"]["company_name"] = LONG
    for i, row in enumerate(named["analysis"]["peers"].get("peers") or []):
        row["company_name"] = f"{LONG[:60 + 8 * (i % 4)].rstrip()} Limited"
    for n in (6, 12):
        _peers(new(f"peers_{n}"), n)
    new("no_ai")["analysis"]["ai_analysis"] = None
    return out


def main(argv: list[str]) -> int:
    source, folder = Path(argv[0]), Path(argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    name = source.name.split(".")[0]
    for key, p in variants(json.loads(source.read_text("utf-8"))).items():
        (folder / f"{name}-{key}.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
        print(f"{name}-{key}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
