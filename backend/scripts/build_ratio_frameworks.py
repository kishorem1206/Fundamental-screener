"""Builds app/fundamental/ratios/frameworks.json from the audit's catalogue of the reference page.

    uv run python scripts/build_ratio_frameworks.py          # rewrite the file
Every ratio label becomes an id from registry.yaml. Example companies are left out: they are reference data for the
audit, not something the app lists."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
CATALOGUE = BACKEND.parent / "docs" / "audits" / "industry-ratios" / "appendix" / "framework_catalogue.json"
OUT = BACKEND / "app" / "fundamental" / "ratios" / "frameworks.json"
PREFIX = {"business_model": "bm", "industry_band": "band", "under_review": "review"}


def slug(kind: str, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", re.sub(r"\(.*?\)", "", name).lower().replace("&", "and")).strip("_")
    return f"{PREFIX[kind]}.{base}"


def bound(text: str | None) -> dict | None:
    """'≥ 1.5%' -> {"op": "min", "value": 1.5}"""
    if not text:
        return None
    m = re.fullmatch(r"([≥≤])\s*(-?[\d.]+)\s*(%|x|pts|days)?", text.replace("±", "").strip())
    if not m:
        raise SystemExit(f"cannot read the band {text!r}")
    return {"op": "min" if m[1] == "≥" else "max", "value": float(m[2])}


def note(definition: str | None) -> str | None:
    """The framework's own caveat: what follows the first sentence of a definition."""
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z])", definition or "", maxsplit=1)
    return parts[1] if len(parts) == 2 else None


def build() -> dict:
    from app.fundamental.ratios import registry

    def rid(label: str) -> str:
        found = registry.id_for_page_label(label)
        if found is None:
            raise SystemExit(f"no definition for the page label {label!r}")
        return found

    out = []
    for f in json.loads(CATALOGUE.read_text(encoding="utf-8"))["frameworks"]:
        row = {"id": slug(f["type"], f["name"]), "type": f["type"], "name": f["name"], "economics": f["economics"]}
        for tier in ("first_level", "supporting"):
            row[tier] = []
            for r in f[tier]:
                item: dict = {"ratio": rid(r["ratio"])}
                if f["type"] == "industry_band" and (r.get("good") or r.get("fair")):
                    item |= {"good": bound(r.get("good")), "fair": bound(r.get("fair"))}
                if f["type"] == "business_model" and (n := note(r.get("definition"))) and registry.get(item["ratio"]).direction == "context":
                    item["note"] = n
                if item["ratio"] not in {x["ratio"] for t in ("first_level", "supporting") for x in row.get(t, [])}:
                    row[tier].append(item)
        row["valuation"] = [rid(v["measure"]) for v in f["valuation_context"]]
        row["misleading"] = f["misleading"]
        out.append(row)
    return {"version": "1.0.0", "source": "Mindful Finance, Ratios by industry, engine business-model-context-v3, saved 23 Dec 2026",
            "source_class": "B", "frameworks": out}


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(data["frameworks"]), "frameworks")
