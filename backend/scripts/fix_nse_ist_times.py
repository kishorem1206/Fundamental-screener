"""One-off correction, 7 Dec 2026: NSE's filing times were stored 5½ hours late.

`app/ingestion/nse_filings._parse_datetime` tagged NSE's Indian clock times as UTC (fixed the same day: they are now
tagged IST). Every `documents.published_at` written from that parser is therefore 5 h 30 min later than the real
moment. This moves those rows back by 5 h 30 min.

Rows corrected: `source = 'NSE'` and `document_type` in RESULTS_XBRL, BRSR_XBRL, ANNUAL_REPORT, COMPANY_FILING, with a
`published_at`. These are the only kinds written from the parser (app/fundamental/bie/pipeline.py, bie/kpis.py).
Other sources and kinds are not touched: NSE_ANNOUNCEMENTS and the like hold the app's own clock; the annual-report
ingestion uses its own source names and stores no time.

Only rows retrieved before the code fix (`--before`, default the moment the parser fix went in) are moved, so a row
written by the fixed parser is never shifted. A marker in Redis stops a second run unless `--force`. `--undo` moves
the same rows forward again.

    uv run python scripts/fix_nse_ist_times.py --dry-run      # counts only
    uv run python scripts/fix_nse_ist_times.py                # apply
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.infrastructure.database.client import get_db  # noqa: E402
from app.infrastructure.redis.client import cache_get, cache_set  # noqa: E402

KINDS = ("RESULTS_XBRL", "BRSR_XBRL", "ANNUAL_REPORT", "COMPANY_FILING")
MARKER = "fix:nse_ist_times:v1"
FIX_AT = "2026-12-07T16:45:00+00:00"        # the parser fix (22:15 IST, 7 Dec 2026)
WHERE = "source = 'NSE' and document_type = any(:k) and published_at is not null and retrieved_at < :before"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--before", default=FIX_AT, help="only rows retrieved before this moment (ISO, with offset)")
    a = ap.parse_args()
    before = datetime.fromisoformat(a.before)
    db = get_db()
    try:
        print("database:", db.execute(text("select current_database()")).scalar())
        rows = db.execute(text(f"select document_type, count(*), min(published_at), max(published_at) from documents where {WHERE} group by 1 order by 1"),
                          {"k": list(KINDS), "before": before}).all()
        for r in rows:
            print(f"  {r[0]:15s} {r[1]:6d}  {r[2]} … {r[3]}")
        if a.dry_run:
            return 0
        done = cache_get(MARKER)
        if done and not a.force and not a.undo:
            print(f"already applied ({done}); --force to apply again")
            return 1
        sign = "+" if a.undo else "-"
        n = db.execute(text(f"update documents set published_at = published_at {sign} interval '5 hours 30 minutes' where {WHERE}"),
                       {"k": list(KINDS), "before": before}).rowcount
        db.commit()
        cache_set(MARKER, "" if a.undo else f"applied {datetime.now(timezone.utc).isoformat()} to {n} rows", 10 * 365 * 24 * 3600)
        print(("undone" if a.undo else "moved back 5 h 30 min") + f": {n} rows")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
