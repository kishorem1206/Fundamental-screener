"""Phase 0 idempotency audit: run each ingest the full analysis uses twice on one stock in the bench
database and compare the stock's rows after each run.

The first run records its sources (app/bench/replay.py) and the second replays them, so both runs see
identical source data and any difference comes from the write logic itself (duplicate rows, values
appended, counters bumped). Phase 4 must not run a non-idempotent ingest in parallel or retry it until
it is fixed.

    source scripts/bench_env.sh
    uv run python scripts/idempotency_audit.py --out reports/baseline/2026-12-05/idempotency
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from baseline_capture import _clear_bench_files, _clear_bench_redis, _json_rows, _normalise, _stock_tables  # noqa: E402


def _ingests():
    """(name, stock, call(db, stock)) in the order the full analysis runs them."""
    from app.ingestion.annual_report_ingestion import ingest_annual_report
    from app.ingestion.banking_ingestion import ingest_bank_filing
    from app.ingestion.earnings_call_client import ingest_earnings_call_transcript
    from app.ingestion.indianapi_client import ingest_analyst_recommendations
    from app.ingestion.news_search_client import ingest_news_search
    from app.ingestion.pnl_history_client import ingest_pnl_history
    from app.ingestion.quarterly_operating_metrics_ingestion import ingest_quarterly_operating_metrics
    from app.ingestion.quarterly_results_client import ingest_quarterly_results
    from app.ingestion import screener_client as sc
    from app.ingestion.screener_shareholding_client import ingest_screener_shareholding
    from app.ingestion.shareholding_client import ingest_shareholding
    from app.ingestion.tradingview_segments_client import ingest_business_segments
    from app.ingestion.trendlyne_client import ingest_research_reports
    from app.ingestion.valuation_history_client import ingest_valuation_history
    from app.ingestion.yfinance_extended_client import ingest_all as ingest_yfinance_extended
    from app.fundamental.interpretation.brand_extraction import ingest_company_brands

    std = lambda f: (lambda db, s: f(db, company_id=s.id, symbol=s.symbol))  # noqa: E731
    return [
        ("screener.quarterly_metrics", "NSE:HDFCBANK", std(sc.ingest_quarterly_metrics)),
        ("banking.bank_filing", "NSE:HDFCBANK", std(ingest_bank_filing)),
        ("annual_report", "NSE:HDFCBANK", std(ingest_annual_report)),
        ("screener.company_summary", "NSE:INFY", std(sc.ingest_company_summary)),
        ("brands", "NSE:INFY", lambda db, s: ingest_company_brands(db, company_id=s.id)),
        ("earnings_call", "NSE:INFY", lambda db, s: ingest_earnings_call_transcript(
            db, company_id=s.id, symbol=s.symbol, extract_it_metrics=True)),
        ("yfinance_extended", "NSE:INFY", lambda db, s: ingest_yfinance_extended(
            db, company_id=s.id, symbol=s.symbol, exchange=s.exchange, company_name=s.company_name)),
        ("news_search", "NSE:INFY", lambda db, s: ingest_news_search(
            db, company_id=s.id, company_name=s.company_name, symbol=s.symbol)),
        ("analyst_recommendations", "NSE:INFY", std(ingest_analyst_recommendations)),
        ("research_reports", "NSE:INFY", std(ingest_research_reports)),
        ("shareholding", "NSE:INFY", std(ingest_shareholding)),
        ("screener.shareholding", "NSE:INFY", std(ingest_screener_shareholding)),
        ("screener.balance_sheet", "NSE:INFY", std(sc.ingest_balance_sheet)),
        ("screener.cash_flow", "NSE:INFY", std(sc.ingest_cash_flow)),
        ("screener.cash_flow_schedules", "NSE:INFY", std(sc.ingest_cash_flow_schedules)),
        ("screener.ratios", "NSE:INFY", std(sc.ingest_ratios)),
        ("pnl_history", "NSE:INFY", std(ingest_pnl_history)),
        ("quarterly_results", "NSE:INFY", std(ingest_quarterly_results)),
        ("business_segments", "NSE:INFY", std(ingest_business_segments)),
        ("valuation_history", "NSE:INFY", lambda db, s: ingest_valuation_history(
            db, company_id=s.id, symbol=s.symbol, exchange=s.exchange)),
        ("quarterly_operating_metrics", "NSE:INFY", lambda db, s: ingest_quarterly_operating_metrics(
            db, company_id=s.id, symbol=s.symbol, sector_name="Information Technology")),
    ]


def _snapshot(db, stock_id: str, tables: dict[str, str]) -> dict[str, list[str]]:
    out = {}
    for table, column in tables.items():
        rows = _json_rows(db, f'select * from "{table}" where {column} = :sid', sid=stock_id)
        out[table] = sorted(json.dumps(_normalise(r), sort_keys=True, default=str) for r in rows)
    return out


def _compare(before: dict, first: dict, second: dict) -> dict:
    changed = {}
    for table in first:
        a, b = first[table], second[table]
        if a == b:
            continue
        ca, cb = Counter(a), Counter(b)
        changed[table] = {
            "rows_before": len(before.get(table, [])), "rows_after_1": len(a), "rows_after_2": len(b),
            "only_after_2": [r[:300] for r in (cb - ca).elements()][:3],
            "only_after_1": [r[:300] for r in (ca - cb).elements()][:3],
        }
    written = {t: len(first[t]) - len(before.get(t, [])) for t in first if first[t] != before.get(t)}
    return {"idempotent": not changed, "tables_written_by_run_1": written, "differences": changed}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", default="")
    args = parser.parse_args()

    from app.bench import assert_bench

    assert_bench()
    subprocess.run([str(BACKEND / "scripts" / "bench_reset.sh"), "reset"], check=True)
    _clear_bench_redis()
    _clear_bench_files()

    import app.fundamental.bie.jobs as bie_jobs
    from app.bench.replay import Cassette
    from app.infrastructure.database.client import get_db
    from app.infrastructure.database.models import Stock

    bie_jobs.start_in_background = lambda symbol, **kw: "skipped in bench"
    args.out.mkdir(parents=True, exist_ok=True)
    db = get_db()
    tables = _stock_tables(db)
    report = {}
    for name, stock_id, call in _ingests():
        if args.only and name not in args.only.split(","):
            continue
        stock = db.query(Stock).filter_by(id=stock_id).one()
        cassette_dir = args.out / "cassettes" / name
        before = _snapshot(db, stock_id, tables)
        results = []
        for mode in ("record", "replay"):
            cas = Cassette(cassette_dir, mode).install()
            started = time.monotonic()
            error = None
            try:
                call(db, stock)
                db.commit()
            except Exception as e:  # noqa: BLE001
                db.rollback()
                error = f"{type(e).__name__}: {e}"[:300]
            finally:
                cas.uninstall()
            results.append({"mode": mode, "error": error, "elapsed_s": round(time.monotonic() - started, 1),
                            "misses": len(cas.misses) if mode == "replay" else None})
            db.expire_all()
            if mode == "record":
                first = _snapshot(db, stock_id, tables)
        second = _snapshot(db, stock_id, tables)
        entry = _compare(before, first, second) | {"stock": stock_id, "runs": results}
        report[name] = entry
        status = "idempotent" if entry["idempotent"] else "NOT IDEMPOTENT: " + ", ".join(entry["differences"])
        print(f"{name:32s} {stock_id:14s} {status}  wrote={entry['tables_written_by_run_1']}"
              f"  errors={[r['error'] for r in results if r['error']]}", flush=True)
    (args.out / "idempotency.json").write_text(json.dumps(report, indent=1))
    db.close()


if __name__ == "__main__":
    main()
