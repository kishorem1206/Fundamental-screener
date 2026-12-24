"""Today's Top Opportunities: one deduplicated list across every category, ranked by how many genuinely different
conditions line up, not by how many lists a stock is on.

Correlated screens are grouped into one signal FAMILY (a squeeze and tight consolidation are both "contraction"; a
divergence+MACD setup and a monthly lower band reversal are both "reversal"), and a family counts once, at its best
reading. A stock's strength in a category falls away with its rank there (#1 = 100, #20 ≈ 39), so every list counts on the same
scale whatever its own score, and only a high place in a list counts for much. The rank then weighs the best `top_families` families 50/30/20, and adjusts for
entry readiness, extension, the structural reward:risk, volume and any bearish conflict.
"""
from __future__ import annotations

import math

FAMILY = {"trendline": "pre_breakout", "resistance": "pre_breakout", "volume": "participation", "squeeze": "contraction", "consolidation": "contraction",
          "upper": "breakout", "breakouts": "breakout", "expansion": "breakout", "rs": "strength", "high52": "strength",
          "confluence": "trend", "stage2": "trend", "golden": "trend", "trend": "trend",
          "retest": "pullback", "pullback": "pullback", "middle": "pullback",
          "div_macd": "reversal", "monthly_lower": "reversal", "rsi_div": "reversal", "macd_rev": "reversal", "oversold": "reversal", "reclaim": "reversal",
          "refined": "entry", "entry_trigger": "entry", "ltf": "entry", "rr": "entry",
          "ew_wave2": "elliott", "ew_wave4": "elliott", "ew_wave3": "elliott", "ew_abc": "elliott", "ew_fib": "elliott"}
FAMILY_LABEL = {"pre_breakout": "Pre-breakout", "participation": "Volume buildup", "contraction": "Contraction", "breakout": "Breakout / momentum",
                "strength": "Relative strength", "trend": "Trend / alignment", "pullback": "Pullback / retest", "reversal": "Reversal / recovery",
                "entry": "Entry timing", "elliott": "Elliott wave position"}
LEAST = 10  # strength a place must have to count
WEIGHTS = (0.5, 0.3, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


def counts(key: str, x: dict) -> bool:
    """Whether a listed stock counts toward the top list: ranked in its category, and a constructive kind."""
    if x.get("rank") is None:
        return False
    if key == "upper" and x["label"] == "Extended / chase risk":
        return False
    if key == "squeeze" and x["label"] == "Bearish squeeze":
        return False
    if key == "monthly_lower" and (x.get("reversal") != "Reversal developing" or (x.get("structure") or "").startswith("Structural")):
        return False
    return True


def strength(rank: int) -> float:
    """100 for the first place, falling away with each lower one."""
    return 100 * math.exp(-(rank - 1) / 20)


def kinds(categories: dict[str, dict]) -> dict[str, set[str]]:
    """The kinds of list each stock stands high on, as the top list counts them."""
    out: dict[str, set[str]] = {}
    for key, c in categories.items():
        for x in c["items"]:
            if key in FAMILY and counts(key, x) and strength(x["rank"]) >= LEAST:
                out.setdefault(x["id"], set()).add(FAMILY[key])
    return out


def build(categories: dict[str, dict], stocks: dict[str, dict], top_families: int) -> list[dict]:
    hits: dict[str, list[tuple[str, dict, float]]] = {}
    for key, c in categories.items():
        for x in c["items"]:
            if key in FAMILY and counts(key, x):
                # strength falls away with absolute rank (#1 = 100, #20 ≈ 39, #50 ≈ 9): with ~27 lists, a rank percentile let a
                # 50th place in a long list count as top tier, and most leaders tied at 100 (20 Nov 2026)
                if (held := strength(x["rank"])) >= LEAST:          # about the top 47 of a list; lower places add a badge but no real evidence
                    hits.setdefault(x["id"], []).append((key, x, held))
    out = []
    weights = [w for w in WEIGHTS[:top_families]]
    total_w = sum(weights) or 1
    for sid, hs in hits.items():
        st = stocks.get(sid) or {}
        fam: dict[str, dict] = {}
        for key, x, held in hs:
            f = FAMILY[key]
            e = fam.setdefault(f, {"family": f, "label": FAMILY_LABEL[f], "best": 0.0, "categories": []})
            e["categories"].append({"key": key, "title": categories[key]["title"], "rank": x["rank"], "label": x["label"], "strength": round(held, 1)})
            e["best"] = max(e["best"], held)
        ordered = sorted(fam.values(), key=lambda e: -e["best"])
        base_score = sum(w * e["best"] for w, e in zip(weights, ordered)) / total_w
        adj = []
        refined = next((x for k, x, _ in hs if k == "refined"), None)
        timing = refined.get("timing") if refined else None
        if timing in ("ENTRY_TRIGGER_CONFIRMED", "ENTRY_TRIGGER_DEVELOPING", "APPROACHING_ENTRY"):
            adj.append(({"ENTRY_TRIGGER_CONFIRMED": 6, "ENTRY_TRIGGER_DEVELOPING": 4, "APPROACHING_ENTRY": 2}[timing], f"entry readiness: {refined['label'].lower()}"))
        d = (st.get("bb") or {}).get("1D") or {}
        dm = d.get("metrics") or {}
        from app.technical.opportunities.categories import extension
        ext = extension(dm) if dm.get("status") == "OK" else None
        if ext == "High":
            adj.append((-10, "extension risk high: far from the daily middle band"))
        elif ext == "Moderate":
            adj.append((-3, "extension risk moderate"))
        ds = st.get("ds") or {}
        rr = (ds.get("rr") or {}).get("ratio")
        if rr is not None:
            if rr >= 2:
                adj.append((4, f"structural reward:risk {rr:.2f}"))
            elif rr < 1:
                adj.append((-6, f"structural reward:risk only {rr:.2f}"))
        if (ds.get("rvol") or 0) >= 1.5:
            adj.append((2, f"relative volume {ds['rvol']:.2f}"))
        if d.get("signal") in ("BEARISH_BREAKDOWN", "LOWER_BAND_PRESSURE") and "reversal" not in fam:
            adj.append((-8, f"conflict: daily {d['signal'].replace('_', ' ').lower()}"))
        stage = (st.get("stage") or {}).get("stage")
        if stage == 4 and "reversal" not in fam:
            adj.append((-8, "conflict: weekly Stage 4 decline"))
        score = round(max(0.0, min(100.0, base_score + sum(a for a, _ in adj))), 1)
        first = {k: x for k, x, _ in hs}
        why = []
        for e in ordered:
            k = max(e["categories"], key=lambda c: c["strength"])["key"]
            if first[k]["why"]:
                why.append(f"{e['label']}: {first[k]['why'][0]}")
        x0 = hs[0][1]
        out.append({"id": sid, "sym": x0["sym"], "name": x0["name"], "sector": x0["sector"], "idx": x0["idx"], "price": x0["price"], "chg": x0["chg"],
                    "value_cr": x0["value_cr"], "score": score, "base": round(base_score, 1), "families": ordered, "n_families": len(ordered),
                    "n_categories": len(hs), "timing": timing, "timing_label": refined["label"] if refined else None, "readiness": x0.get("readiness"),
                    "extension": ext, "rr": rr, "rr_text": (f"{rr:.2f} (entry {ds['rr'].get('entry_ref')}, invalidation {ds['rr'].get('invalidation_ref')} — {ds['rr'].get('invalidation_basis')}, "
                                                            f"target {ds['rr'].get('target_ref')} — {ds['rr'].get('target_basis')})") if rr is not None else None,
                    "adjustments": [{"points": a, "why": t} for a, t in adj], "why": why})
    out.sort(key=lambda x: (-x["score"], -x["n_families"], x["sym"]))
    for i, x in enumerate(out, 1):
        x["rank"] = i
    return out
