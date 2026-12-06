"""Batch 1e-2 gate: run the real annual-report ingest in Claude mode on the bench for five archived reports
and score the stored ledger rows against tests/gold/extracted_fields/ (value + standalone/consolidated basis).

    source scripts/bench_env.sh && scripts/bench_reset.sh reset
    uv run python scripts/gates/annual_report_gate.py --pdfs reports/baseline/2026-12-05/gold_docs

Makes live Claude Haiku calls (about $0.025 a run). Result on 2026-12-05: 18/18, twice.
"""
import argparse, glob, sys, yaml
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from datetime import datetime
from collections import Counter
from sqlalchemy import text
from app.bench import assert_bench; assert_bench()
from app.config import config
from app.infrastructure.database.client import get_db
from app.ingestion import annual_report_ingestion as ari
from app.llm import client as llm
ap = argparse.ArgumentParser(); ap.add_argument("--pdfs", required=True, help="folder with <SYMBOL>_AR.pdf files")
G = ap.parse_args().pdfs
config.llm_primary = "claude"
costs = []; llm.call_observers.append(lambda r: costs.append(r.cost_usd or 0))
db = get_db()
for sym in ("HDFCBANK", "INFY", "MARUTI", "HINDUNILVR", "PTCIL"):
    pdf = open(f"{G}/{sym}_AR.pdf", "rb").read()
    ari._fetch_nse_annual_report = lambda s, pdf=pdf, sym=sym: (pdf, f"bench/{sym}_AR.pdf", datetime(2026, 6, 1), "local archived copy", f"{sym} annual report 2025-26")
    ari.ingest_annual_report(db, f"NSE:{sym}", sym); db.commit()
metrics = {m for fields in ari._AREA_METRIC_FIELDS.values() for m, _, _ in fields} | {"slippage_ratio"}
score = Counter()
for f in sorted(glob.glob("tests/gold/extracted_fields/*.yaml")):
    y = yaml.safe_load(open(f)); sym = y["symbol"]; by = {}
    for e in y["fields"]:
        if e.get("in_extractor_scope", True): by.setdefault(e["metric"], []).append(e)
    for metric, entries in by.items():
        if metric not in metrics: continue
        got = [(float(v), st, rc) for v, st, rc in db.execute(text(
            "select value, statement_type, reported_or_calculated from fa_metric_data_points where company_id=:c and metric_key=:m "
            "and source in ('NSE_ANNUAL_REPORT','BSE_ANNUAL_REPORT') and created_at > now() - interval '1 hour'"), {"c": f"NSE:{sym}", "m": metric}).all()]
        if all(e["value"] is None for e in entries):
            calc = [e.get("calculated_value") for e in entries if e.get("calculated_value") is not None]
            verdict = "correct-empty" if not got else ("correct (calculated)" if all(rc == "CALCULATED" and any(abs(v - c) < 0.006 for c in calc) for v, st, rc in got) else f"WRONG {got}")
        elif not got: verdict = "MISSING"
        else:
            res = set()
            for v, st, rc in got:
                m = [e for e in entries if e["value"] is not None and abs(v - e["value"]) <= max(0.01, abs(e["value"]) * 1e-4)]
                res.add(("correct" if any(e.get("statement", "").upper() == st for e in m) else "value, WRONG BASIS") if m else f"WRONG VALUE {v}")
            verdict = ", ".join(sorted(res))
        score[verdict.split(" [")[0]] += 1
        print(f"{sym:11s} {metric:28s} gold={[(e['value'], e.get('statement','')[:4]) for e in entries]} stored={[(round(v,2), st[:4], rc[:4]) for v,st,rc in got]} -> {verdict}")
print(dict(score), "| Claude cost $", round(sum(costs), 4))
