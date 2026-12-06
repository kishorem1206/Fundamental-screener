"""Remove identical copies from the metric ledger (fa_metric_data_points), keeping the most recent of each.

Rows are identical when company, metric, period, statement type, source, tier, value, unit, kind,
confidence and formula all match (the same test app/infrastructure/database/metric_store.py now applies
before inserting). Within each such group the row with the latest retrieved_at is kept: it is the one every
read already resolves to (the tie-break is the latest retrieval), so no read changes.

    uv run python scripts/dedupe_metric_ledger.py                 # dry run: counts only
    uv run python scripts/dedupe_metric_ledger.py --apply         # bench / any non-production database
    uv run python scripts/dedupe_metric_ledger.py --apply --confirm-database screener   # production

--apply first copies every row it will delete into fa_metric_data_points_removed_<yyyymmdd> (restore with an
INSERT ... SELECT from it), then deletes in batches.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.bench import database_name  # noqa: E402
from app.config import config  # noqa: E402
from app.infrastructure.database.client import get_engine  # noqa: E402

RANKED = """
    select id, row_number() over (
        partition by company_id, metric_key, period, coalesce(statement_type, ''), source, source_tier, value, unit,
                     reported_or_calculated, confidence, coalesce(calculation_formula, '')
        order by retrieved_at desc, created_at desc, id) as rn
    from fa_metric_data_points
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-database", default="")
    parser.add_argument("--batch", type=int, default=50_000)
    args = parser.parse_args()

    db_name = database_name(config.database_url)
    print("database:", db_name)
    engine = get_engine()
    with engine.connect() as conn:
        total = conn.execute(text("select count(*) from fa_metric_data_points")).scalar()
        extra = conn.execute(text(f"select count(*) from ({RANKED}) r where rn > 1")).scalar()
    print(f"rows {total:,}; identical copies to remove {extra:,}; rows after {total - extra:,}")
    if not args.apply or extra == 0:
        return
    if db_name == "screener" and args.confirm_database != "screener":
        raise SystemExit("production database: add --confirm-database screener to apply")

    backup = f"fa_metric_data_points_removed_{date.today():%Y%m%d}"
    started = time.monotonic()
    with engine.begin() as conn:
        conn.execute(text(f"create table if not exists {backup} (like fa_metric_data_points including defaults)"))
        conn.execute(text(f"insert into {backup} select * from fa_metric_data_points where id in "
                          f"(select id from ({RANKED}) r where rn > 1)"))
        saved = conn.execute(text(f"select count(*) from {backup}")).scalar()
    print(f"backed up {saved:,} rows to {backup}")
    removed = 0
    while True:
        with engine.begin() as conn:
            n = conn.execute(text(f"delete from fa_metric_data_points where id in "
                                  f"(select id from {backup} b where exists (select 1 from fa_metric_data_points f "
                                  f"where f.id = b.id) limit :n)"), {"n": args.batch}).rowcount
        removed += n
        print(f"  removed {removed:,}", flush=True)
        if n == 0:
            break
    with engine.connect() as conn:
        after = conn.execute(text("select count(*) from fa_metric_data_points")).scalar()
    print(f"done in {time.monotonic() - started:.0f}s: {total:,} -> {after:,} rows")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        # no parallel workers: the Postgres container's 64 MB /dev/shm is too small for them
        conn.execute(text("set max_parallel_maintenance_workers = 0"))
        conn.execute(text("vacuum analyze fa_metric_data_points"))
    print("vacuum analyze done")


if __name__ == "__main__":
    main()
