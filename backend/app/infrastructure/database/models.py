from datetime import date, datetime
from sqlalchemy import (
    Date,
    String, Boolean, Integer, SmallInteger, BigInteger, Numeric, Text,
    DateTime, Float, JSON, ForeignKey, Index, UniqueConstraint,
    PrimaryKeyConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from pgvector.sqlalchemy import Vector


class Base(DeclarativeBase):
    pass


# Read-only mirror of existing stocks table (no new columns added)
class Stock(Base):
    __tablename__ = "stocks"
    __table_args__ = {"extend_existing": True}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    exchange: Mapped[str] = mapped_column(String, nullable=False)
    company_name: Mapped[str] = mapped_column(String, nullable=False)
    isin: Mapped[str | None] = mapped_column(String, nullable=True)
    kite_instrument_token: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    tradingview_symbol: Mapped[str | None] = mapped_column(String, nullable=True)
    sector: Mapped[str | None] = mapped_column(String, nullable=True)
    industry: Mapped[str | None] = mapped_column(String, nullable=True)
    basic_industry: Mapped[str | None] = mapped_column(String, nullable=True)
    macro_sector: Mapped[str | None] = mapped_column(String, nullable=True)
    market_cap: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    shares_outstanding: Mapped[float | None] = mapped_column(Numeric(20, 0), nullable=True)   # NSE issued size (app/prices/nse_market.py)
    shares_as_of: Mapped[date | None] = mapped_column(Date, nullable=True)
    market_cap_category: Mapped[str | None] = mapped_column(String, nullable=True)
    market_cap_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Set only for mainboard (EQ/BE) issues promoted from `fa_ipo_issues`
    # into the stocks universe (app/ingestion/nse_ipo_client.py) — None for
    # every stock added before this feature existed, and for anything not
    # a recent listing. `is_ipo` (a stock has this set at all) and "recent"
    # (this date within some window) are both just filters on this one
    # column, not separate flags.
    ipo_listing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FundamentalAnalysis(Base):
    __tablename__ = "fa_analyses"

    id: Mapped[str] = mapped_column(String, primary_key=True)                 # FA-2026-000001
    stock_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String, nullable=False, default="QUEUED")
    # QUEUED | RUNNING | COMPLETED | FAILED | CANCELLED
    # "app", or "scheduler" for the day-after-results job, which runs in its own process
    started_by: Mapped[str] = mapped_column(String, nullable=False, default="app")
    current_stage: Mapped[str | None] = mapped_column(String, nullable=True)
    stage_progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    overall_progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Summary scores
    overall_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    data_quality_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    ai_rating: Mapped[str | None] = mapped_column(String, nullable=True)
    valuation_rating: Mapped[str | None] = mapped_column(String, nullable=True)

    # All analysis data stored as JSON
    company_info: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    financial_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # raw yfinance
    metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)           # calculated metrics
    metric_validations: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)            # component scores
    sector_analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    peers: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    risks: Mapped[list | None] = mapped_column(JSON, nullable=True)
    catalysts: Mapped[list | None] = mapped_column(JSON, nullable=True)
    ai_analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)      # LLM output
    report_blueprint: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # local-Llama modular narrative (Stage L1)
    report_path: Mapped[str | None] = mapped_column(String, nullable=True)

    model_version: Mapped[str | None] = mapped_column(String, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String, nullable=True)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("fa_analyses_stock_idx", "stock_id"),
        Index("fa_analyses_status_idx", "status"),
        Index("fa_analyses_created_idx", "created_at"),
        Index("fa_analyses_stock_created_idx", "stock_id", "created_at"),
    )


class AgentRun(Base):
    __tablename__ = "fa_agent_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    analysis_id: Mapped[str] = mapped_column(
        String, ForeignKey("fa_analyses.id", ondelete="CASCADE"), nullable=False
    )
    stage_name: Mapped[str] = mapped_column(String, nullable=False)
    agent_name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="RUNNING")
    # RUNNING | COMPLETED | FAILED | SKIPPED
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String, nullable=True)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("fa_agent_runs_analysis_idx", "analysis_id"),
        Index("fa_agent_runs_stage_idx", "analysis_id", "stage_name"),
    )


class BulkMetrics(Base):
    """Whole-universe cache of compute_metrics() output — Architecture v2
    Stage 2. One row per stock, refreshed by app/fundamental/screening/bulk_metrics.py's
    bounded batch job. Deliberately separate from FundamentalAnalysis.metrics
    (same shape, but that only exists for the ~15 stocks that have gone
    through a full 13-stage analysis) — this table exists so the declarative
    screening engine has real breadth to run rules against."""

    __tablename__ = "fa_bulk_metrics"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    stock_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("fa_bulk_metrics_stock_idx", "stock_id"),
    )


class CompanyScore(Base):
    """Latest score snapshot per company — one row per stock, upserted after
    every completed analysis (app/fundamental/pipeline/company_scores.py). Exists because
    the six category scores + overall otherwise live only inside each
    analysis's `scores` JSON, and a full analysis takes minutes per stock —
    this table makes the whole analysed universe filterable/sortable by any
    one score or a combination in a single indexed query. `scored_at` is the
    date the scores were computed; `latest_quarter_end` is the newest
    quarterly result in the ledger at that time, so a stale row (company has
    reported a newer quarter since) is detectable. Fundamentals only move
    when a quarter is reported, so re-analysing simply overwrites the row
    with fresher numbers and a new date."""

    __tablename__ = "fa_company_scores"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    stock_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    analysis_id: Mapped[str | None] = mapped_column(String, nullable=True)
    overall: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    growth: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    profitability: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    cash_flow: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    balance_sheet: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    efficiency: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    valuation: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    overall_rating: Mapped[str | None] = mapped_column(String, nullable=True)
    valuation_view: Mapped[str | None] = mapped_column(String, nullable=True)
    weights: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    red_flags: Mapped[list | None] = mapped_column(JSON, nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    latest_quarter_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("fa_company_scores_overall_idx", "overall"),
        Index("fa_company_scores_growth_idx", "growth"),
        Index("fa_company_scores_profitability_idx", "profitability"),
        Index("fa_company_scores_cash_flow_idx", "cash_flow"),
        Index("fa_company_scores_balance_sheet_idx", "balance_sheet"),
        Index("fa_company_scores_efficiency_idx", "efficiency"),
        Index("fa_company_scores_valuation_idx", "valuation"),
    )


class StockBusinessProfile(Base):
    """Yahoo business description + industry per stock — used only by peer
    selection (app/fundamental/pipeline/peer_selection.py) to find same-business peers."""
    __tablename__ = "fa_stock_business_profile"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    yahoo_industry: Mapped[str | None] = mapped_column(String, nullable=True)
    yahoo_sector: Mapped[str | None] = mapped_column(String, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class QuickScore(Base):
    """Yahoo-only quick-analysis scores (app/fundamental/quick_analysis/) — deliberately a
    SEPARATE table from `fa_company_scores` (full-pipeline scores): the two are
    produced by different methods with different accuracy (see
    app/fundamental/quick_analysis/README.md) and must never be clubbed. One row per
    company, upserted each time the quick analysis is re-run; `scored_at` is
    the date, `latest_fy` the newest fiscal year in the Yahoo data used."""

    __tablename__ = "fa_quick_scores"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    stock_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    sector_framework: Mapped[str | None] = mapped_column(String, nullable=True)
    overall: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    growth: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    # The two components blended into `growth` above (scoring.py's
    # `_growth_score()`) — stored separately (2026-09-27) so the Quick
    # Screener can filter/sort on either one, not just the blend. Full-
    # pipeline `fa_company_scores` has no equivalent columns yet — these
    # live only here.
    growth_annual: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    growth_quarterly: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    profitability: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    cash_flow: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    balance_sheet: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    efficiency: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    valuation: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    overall_rating: Mapped[str | None] = mapped_column(String, nullable=True)
    valuation_view: Mapped[str | None] = mapped_column(String, nullable=True)
    weights: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    red_flags: Mapped[list | None] = mapped_column(JSON, nullable=True)
    refinement: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    latest_fy: Mapped[str | None] = mapped_column(String, nullable=True)
    method_version: Mapped[str] = mapped_column(String, nullable=False)
    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("fa_quick_scores_overall_idx", "overall"),
        Index("fa_quick_scores_growth_idx", "growth"),
        Index("fa_quick_scores_profitability_idx", "profitability"),
        Index("fa_quick_scores_cash_flow_idx", "cash_flow"),
        Index("fa_quick_scores_balance_sheet_idx", "balance_sheet"),
        Index("fa_quick_scores_efficiency_idx", "efficiency"),
        Index("fa_quick_scores_valuation_idx", "valuation"),
    )


class IPOIssue(Base):
    """Raw NSE past/upcoming-issue data (app/ingestion/nse_ipo_client.py) —
    every security type NSE reports (EQ/BE/SME/DEBT/N0/IV/RR/...), not just
    the mainboard equity subset this app actually analyses. `stock_id` is
    set only once the issue has been promoted into `stocks` (mainboard
    EQ/BE, see nse_ipo_client.py's promotion step) — most rows (SME, debt,
    InvITs, REITs) never get one. One row per (symbol, issue_start_date):
    a company can raise more than once (an FPO after its IPO)."""

    __tablename__ = "fa_ipo_issues"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_name: Mapped[str] = mapped_column(String, nullable=False)
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    security_type: Mapped[str] = mapped_column(String, nullable=False)
    issue_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    price_range_low: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    price_range_high: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    issue_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    issue_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    listing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str | None] = mapped_column(String, nullable=True)
    stock_id: Mapped[str | None] = mapped_column(String, ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("symbol", "issue_start_date", name="uq_ipo_issue_symbol_start"),
        Index("ix_fa_ipo_issues_symbol", "symbol"),
        Index("ix_fa_ipo_issues_listing_date", "listing_date"),
    )


class Shareholding(Base):
    """One (company, quarter) shareholding-pattern snapshot from NSE —
    Architecture v2 Stage 3. promoter_pct/public_pct come straight from
    NSE's summary API; pledge_pct is parsed out of that quarter's linked
    XBRL filing (see app/ingestion/shareholding_client.py)."""

    __tablename__ = "shareholding"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    period_end: Mapped[str] = mapped_column(String, nullable=False)
    promoter_pct: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    public_pct: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    pledge_pct: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("shareholding_company_idx", "company_id", "period_end"),
        UniqueConstraint("company_id", "period_end", name="shareholding_company_period_uq"),
    )


class ShareholdingScreener(Base):
    """Supplementary promoter/FII/DII/public holding history from
    Screener.in (app/ingestion/screener_shareholding_client.py) — kept in
    its own table, never merged into `Shareholding`. Screener's own
    shareholding section has no pledge % field at all (confirmed by
    grepping openscreener's source, 2026-09-13), so it can never be
    authoritative for governance flags — it exists only to extend
    promoter/public trend depth beyond NSE's current 2022-on window (back
    to Mar 2017 on Screener) and to add the FII/DII split NSE's summary API
    doesn't expose. `frequency` distinguishes quarterly vs yearly rows
    since Screener reports both independently, not one derived from the
    other."""

    __tablename__ = "shareholding_screener"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    period_end: Mapped[str] = mapped_column(String, nullable=False)
    frequency: Mapped[str] = mapped_column(String, nullable=False)  # "quarterly" | "yearly"
    promoter_pct: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    fii_pct: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    dii_pct: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    public_pct: Mapped[float | None] = mapped_column(Numeric(6, 3), nullable=True)
    shareholder_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("shareholding_screener_company_idx", "company_id", "period_end"),
        UniqueConstraint(
            "company_id", "period_end", "frequency",
            name="shareholding_screener_company_period_freq_uq",
        ),
    )


class GovernanceEvent(Base):
    """A deterministic, evidence-backed governance flag derived from
    shareholding trends — Architecture v2 Stage 3. Never an LLM-inferred
    conclusion; `evidence` always carries the exact values that produced it."""

    __tablename__ = "governance_events"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String, nullable=False)
    severity: Mapped[str] = mapped_column(String, nullable=False)
    event_date: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False, default="NSE_SHAREHOLDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("governance_events_company_idx", "company_id"),
        UniqueConstraint("company_id", "event_type", "event_date", name="governance_events_dedup_uq"),
    )


class ValuationHistory(Base):
    """One fiscal year's real historical P/E and P/B — Architecture v2
    Stage 4. Genuinely different from engine.py's implied_pe_series()
    (which divides CURRENT price by historical EPS as a cheap proxy): this
    uses the actual price at the time, from a real monthly price series.
    Each year's eps/book_value_per_share is taken from whichever source had
    it (Screener.in preferred for depth, yfinance filling gaps) — tracked
    per-field via eps_source/bvps_source, not a single hard-picked source."""

    __tablename__ = "valuation_history"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    period_end: Mapped[str] = mapped_column(String, nullable=False)
    eps: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    eps_source: Mapped[str | None] = mapped_column(String, nullable=True)
    price: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    price_date: Mapped[str | None] = mapped_column(String, nullable=True)
    pe: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    book_value_per_share: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    bvps_source: Mapped[str | None] = mapped_column(String, nullable=True)
    pb: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("valuation_history_company_idx", "company_id", "period_end"),
        UniqueConstraint("company_id", "period_end", name="valuation_history_company_period_uq"),
    )


class AnalystConsensus(Base):
    """Third-party analyst sentiment/target-price snapshot (e.g. IndMoney).
    Deliberately separate from MetricDataPoint's fact ledger — this is
    external OPINION, never blended into this platform's own deterministic
    scoring or treated as a source of truth. See migration 0012's docstring
    for the full rationale, including why ingestion here is agent-fetched
    (via an MCP connector only a Claude session can reach) rather than an
    autonomous backend batch job like every other source in this app."""

    __tablename__ = "analyst_consensus"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    num_analysts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sentiment: Mapped[str | None] = mapped_column(String, nullable=True)
    buy_pct: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    hold_pct: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    sell_pct: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    target_price_mean: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    target_price_low: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    target_price_high: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    price_at_capture: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    implied_upside_pct: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="INDMONEY")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("analyst_consensus_company_idx", "company_id"),
        UniqueConstraint("company_id", "source", name="analyst_consensus_company_source_uq"),
    )


class Document(Base):
    """Metadata for a raw source file durably stored in MinIO —
    Architecture v2 Stage 7. The actual bytes live in object storage
    (app/infrastructure/storage/minio_client.py); this row is queryable
    provenance, with a sha256 to detect if a source ever silently changes
    its file."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    # Nullable since 0035: sector- and economy-level sources (a bond-yield
    # table, an IMF forecast) belong to no single company.
    company_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=True
    )
    source: Mapped[str] = mapped_column(String, nullable=False)
    document_type: Mapped[str] = mapped_column(String, nullable=False)
    url: Mapped[str | None] = mapped_column(String, nullable=True)
    sha256: Mapped[str] = mapped_column(String, nullable=False)
    storage_key: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Citation fields (0035, app/fundamental/bie): what a reader needs to find and trust
    # the source. `human_url` is a readable rendering of a data file (NSE's
    # iXBRL page for an XBRL instance) when one exists.
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String, nullable=True)
    human_url: Mapped[str | None] = mapped_column(String, nullable=True)
    link_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    link_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("documents_company_idx", "company_id", "document_type"),
    )


class BieFact(Base):
    """One sourced fact for the Business Intelligence Engine (app/fundamental/bie) —
    numeric or textual, about a company, a sector, or the economy.

    Separate from `fa_metric_data_points` on purpose: that ledger has no
    dimension (a segment, a subsidiary) and no page/locator, and 99.5% of
    its rows cite an aggregator page. Every row here passes
    `app/fundamental/bie/evidence.py`'s write gate: a document-sourced fact carries the
    archived document, a direct URL and a locator (PDF page or data-file
    element); a calculated fact lists the facts it was computed from.

    `nature` keeps what the company reported apart from what it merely
    claims, what management guides to, and what this app assumes."""

    __tablename__ = "bie_facts"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    scope: Mapped[str] = mapped_column(String, nullable=False)  # COMPANY | SECTOR | MACRO
    company_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=True
    )
    sector: Mapped[str | None] = mapped_column(String, nullable=True)

    fact_type: Mapped[str] = mapped_column(String, nullable=False)
    key: Mapped[str] = mapped_column(String, nullable=False)
    dimension: Mapped[str] = mapped_column(String, nullable=False, default="")  # segment / entity name, "" if none
    period_type: Mapped[str] = mapped_column(String, nullable=False, default="NA")  # FY | Q | YTD | INSTANT | NA
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    statement_type: Mapped[str] = mapped_column(String, nullable=False, default="NA")  # STANDALONE | CONSOLIDATED | NA

    value_num: Mapped[float | None] = mapped_column(Numeric(28, 6), nullable=True)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String, nullable=True)
    attributes: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    nature: Mapped[str] = mapped_column(String, nullable=False)
    # REPORTED | COMPANY_CLAIM | MANAGEMENT_GUIDANCE | THIRD_PARTY | CALCULATED | ANALYST_ASSUMPTION

    document_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    locator_type: Mapped[str] = mapped_column(String, nullable=False)  # PAGE | XBRL | JSON | TABLE | NONE
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-based PDF page, not the printed number
    locator: Mapped[str | None] = mapped_column(Text, nullable=True)  # element + context, JSON path, table row
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)  # source text the value was read from
    extraction_method: Mapped[str] = mapped_column(String, nullable=False)
    source_tier: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence: Mapped[str] = mapped_column(String, nullable=False)  # HIGH | MEDIUM | LOW
    inputs: Mapped[list | None] = mapped_column(JSON, nullable=True)  # ids of the facts a CALCULATED fact used
    formula: Mapped[str | None] = mapped_column(Text, nullable=True)

    verification_status: Mapped[str] = mapped_column(String, nullable=False, default="UNVERIFIED")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("bie_facts_company_idx", "company_id", "fact_type", "key"),
        Index("bie_facts_sector_idx", "scope", "sector", "fact_type"),
        Index("bie_facts_document_idx", "document_id"),
    )


class ConcallTranscript(Base):
    """One earnings-call transcript filing — Concall Intelligence System,
    Stage C0. The raw PDF lives in the existing `documents`/MinIO storage
    (`document_id` FK); this row is the transcript-specific metadata layer
    (quarter, call date, named management participants) parsed from the
    transcript's own cover page. `management_participants` here is a
    best-effort summary parsed in C0 — Stage C1's speaker/role parser
    builds its own authoritative name→role map per utterance and doesn't
    depend on this field being perfect."""

    __tablename__ = "concall_transcripts"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[str] = mapped_column(
        String, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    quarter: Mapped[str | None] = mapped_column(String, nullable=True)  # "Q1 FY27"
    call_date: Mapped[str | None] = mapped_column(String, nullable=True)  # ISO date
    filing_date: Mapped[str | None] = mapped_column(String, nullable=True)  # ISO date
    management_participants: Mapped[list | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="NSE")
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    extraction_status: Mapped[str] = mapped_column(String, nullable=False, default="PENDING")
    # PENDING | PARSED (Stage C1) | EXTRACTED (Stage C3)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("concall_transcripts_company_idx", "company_id", "call_date"),
    )


class ConcallUtterance(Base):
    """One speaker turn from a parsed transcript — Concall Intelligence
    System, Stage C1. Deterministic regex parsing only (app/ingestion/
    concall_parser.py), no LLM here — `speaker_role`/`section` are exactly
    what make Stage C3's guidance extraction safe to restrict to management
    utterances only, so an analyst's question can never become "guidance"."""

    __tablename__ = "concall_utterances"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    transcript_id: Mapped[str] = mapped_column(
        String, ForeignKey("concall_transcripts.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker_name: Mapped[str] = mapped_column(String, nullable=False)
    speaker_role: Mapped[str] = mapped_column(String, nullable=False)
    # CEO | CFO | Deputy MD | COO | Chairman | Management | Analyst | Moderator
    section: Mapped[str] = mapped_column(String, nullable=False)  # opening_remarks | qa
    text: Mapped[str] = mapped_column(Text, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("concall_utterances_transcript_idx", "transcript_id", "sequence"),
    )


class ConcallChunk(Base):
    """One embedded chunk (currently one per utterance — see app/ingestion/
    concall_parser.py's utterance granularity, merged-paragraph chunking is
    a possible future refinement, not needed yet) — Concall Intelligence
    System, Stage C2. pgvector was already installed and enabled in this
    Postgres instance before this stage started (confirmed live via
    `pg_extension`, docker-compose's postgres image is `pgvector/pgvector:
    pg16`) — no new infrastructure, just a new table using it. Embedded
    with `qwen3-embedding` (app/fundamental/interpretation/embeddings.py) — see that
    module's docstring for why, not EmbeddingGemma as the source doc names."""

    __tablename__ = "concall_chunks"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    transcript_id: Mapped[str] = mapped_column(
        String, ForeignKey("concall_transcripts.id", ondelete="CASCADE"), nullable=False
    )
    utterance_id: Mapped[str] = mapped_column(
        String, ForeignKey("concall_utterances.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    speaker_role: Mapped[str] = mapped_column(String, nullable=False)
    section: Mapped[str] = mapped_column(String, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(4096), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("concall_chunks_company_idx", "company_id"),
    )


class ManagementGuidance(Base):
    """One structured guidance/outlook statement extracted from a
    management utterance — Concall Intelligence System, Stage C3. Local-
    Llama-extracted (app/fundamental/interpretation/guidance_extraction.py), restricted
    to CEO/CFO/Management-role utterances only (never an analyst's
    question — enforced upstream by the extraction call site, not by this
    schema). `status`/`change_midpoint` are computed deterministically in
    Python by comparing against `previous_guidance_id`, never assigned by
    the LLM — matches the doc's explicit "Llama never does the numerical
    comparison" rule, same principle already applied in the P&L system."""

    __tablename__ = "management_guidance"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    transcript_id: Mapped[str] = mapped_column(
        String, ForeignKey("concall_transcripts.id", ondelete="CASCADE"), nullable=False
    )
    utterance_id: Mapped[str] = mapped_column(
        String, ForeignKey("concall_utterances.id", ondelete="CASCADE"), nullable=False
    )
    quarter: Mapped[str | None] = mapped_column(String, nullable=True)
    speaker_role: Mapped[str] = mapped_column(String, nullable=False)

    metric: Mapped[str] = mapped_column(String, nullable=False)  # e.g. "EBITDA_margin"
    category: Mapped[str | None] = mapped_column(String, nullable=True)  # Financial | Operating | Capital Allocation | Business
    period: Mapped[str | None] = mapped_column(String, nullable=True)  # e.g. "FY27"
    guidance_type: Mapped[str] = mapped_column(String, nullable=False)  # quantitative | qualitative

    target_low: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    target_high: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    target_value: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    unit: Mapped[str | None] = mapped_column(String, nullable=True)

    statement: Mapped[str] = mapped_column(Text, nullable=False)  # verbatim source text
    tone: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[str | None] = mapped_column(String, nullable=True)  # high | medium | low
    certainty: Mapped[str | None] = mapped_column(String, nullable=True)  # explicit | conditional | aspirational
    conditional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    status: Mapped[str] = mapped_column(String, nullable=False, default="NEW")
    # NEW | REITERATED | UPGRADED | DOWNGRADED | WITHDRAWN | ACHIEVED | MISSED | PARTIALLY_ACHIEVED
    previous_guidance_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("management_guidance.id", ondelete="SET NULL"), nullable=True
    )
    change_midpoint: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)

    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("management_guidance_company_metric_idx", "company_id", "metric", "period"),
    )


class ManagementCredibility(Base):
    """Deterministic guidance-consistency summary per (company, metric) —
    Concall Intelligence System, Stage C4. Computed purely in Python from
    `ManagementGuidance.status` history (app/fundamental/interpretation/credibility.py)
    — no LLM involved. This is the CONSISTENCY signal (how often guidance
    for this metric was reiterated vs revised), not the doc's full "hit
    rate vs actual reported results" — that needs cross-referencing against
    real subsequent P&L figures (app/fundamental/calculations/pnl_engine.py) via a
    metric-name mapping bridge that doesn't exist yet, deliberately left as
    future work rather than approximated."""

    __tablename__ = "management_credibility"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    metric: Mapped[str] = mapped_column(String, nullable=False)
    guidance_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    upgraded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    downgraded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reiterated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_status: Mapped[str | None] = mapped_column(String, nullable=True)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("company_id", "metric", name="management_credibility_company_metric_uq"),
    )


class ManagementPromise(Base):
    """One non-numerical forward commitment ("we will launch the new plant
    in Q3") — Concall Intelligence System, Stage C4. Populated
    deterministically from Stage C3's already-extracted qualitative
    `ManagementGuidance` rows (no new LLM call — the qualitative/promise
    distinction in the source doc is fuzzy anyway, "not every important
    statement is numerical"). `status` starts PENDING; verifying it against
    what actually happened needs either a subsequent quarter's transcript
    explicitly following up or real reported data — genuinely future work,
    not implemented this stage (see doc §22/41's own verification_metric
    field, which needs the same P&L cross-reference bridge noted on
    ManagementCredibility above)."""

    __tablename__ = "management_promises"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    guidance_id: Mapped[str] = mapped_column(
        String, ForeignKey("management_guidance.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    promise: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String, nullable=True)
    target_date: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="PENDING")
    # PENDING | ON_TRACK | ACHIEVED | DELAYED | MISSED | PARTIALLY_ACHIEVED | CANCELLED
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("management_promises_company_idx", "company_id"),
    )


class CompanySummary(Base):
    """Screener.in's free-text company description + revenue-mix-style
    key_points, one row per company. Used both as MCP/API context and
    injected into the HTML/PDF report's company overview section.
    governance_risk (2026-09-13) holds yfinance's audit/board/compensation/
    shareholder-rights/overall risk scores (1-10, Yahoo's own scale) —
    five small numbers, not worth a separate table."""

    __tablename__ = "company_summary"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    about: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_points: Mapped[str | None] = mapped_column(Text, nullable=True)
    governance_risk: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="SCREENER")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BusinessSegment(Base):
    """Per-segment revenue, one row per company+segment+fiscal_year —
    Deep Research System, Stage R1. Genuinely new: nothing in this codebase
    extracted business-segment-level revenue before this (confirmed via a
    full-codebase grep — only unfulfilled `na_message` placeholders existed
    in several sector files, e.g. automobile.py/pharma.py/chemicals.py).
    Sourced from TradingView's financials-segments page (see
    app/ingestion/tradingview_segments_client.py) — free, no login wall,
    confirmed live to return a genuine multi-year per-segment revenue table
    (not just a current-quarter snapshot)."""

    __tablename__ = "business_segments"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    segment_name: Mapped[str] = mapped_column(String, nullable=False)
    fiscal_year: Mapped[str] = mapped_column(String, nullable=False)  # e.g. "2025" (calendar year TradingView reports under)
    revenue: Mapped[float] = mapped_column(Numeric(20, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String, nullable=False, default="INR")
    source: Mapped[str] = mapped_column(String, nullable=False, default="TRADINGVIEW")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("business_segments_company_idx", "company_id"),
        UniqueConstraint(
            "company_id", "segment_name", "fiscal_year",
            name="business_segments_company_segment_year_uq",
        ),
    )


class BrokerResearchReport(Base):
    """Dated individual broker research-report history (Trendlyne, free
    metadata table — 2026-09-14). Deliberately distinct from
    AnalystConsensus: that table is a current-snapshot aggregate (mean
    target, buy/hold/sell %), this is the actual dated history of who
    called what, when, and whether the target was later hit — not
    reproducible from any source already in this app. The underlying PDF
    report text is login-gated on Trendlyne and NOT scraped here; only the
    free table row (broker, date, rating, target, price-at-reco) is."""

    __tablename__ = "broker_research_reports"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    report_date: Mapped[str] = mapped_column(String, nullable=False)  # ISO date
    broker_name: Mapped[str] = mapped_column(String, nullable=False)
    rating: Mapped[str | None] = mapped_column(String, nullable=True)
    target_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    ltp_at_capture: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    price_at_reco: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    change_since_reco_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    upside_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    reco_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    target_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    report_url: Mapped[str | None] = mapped_column(String, nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="TRENDLYNE")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("broker_research_reports_company_idx", "company_id"),
        UniqueConstraint(
            "company_id", "report_date", "broker_name",
            name="broker_research_reports_company_date_broker_uq",
        ),
    )


class CompanyBrand(Base):
    """Structured brand-level facts — Premium PDF System, Stage B1
    (2026-09-14). Extracted from CompanySummary.key_points (the full,
    logged-in Screener.in text — see screener_client.py's
    _fetch_full_key_points), the only source in this codebase that
    mentions individual brand names/market shares. Previously only
    available as unstructured prose; every field here must be literally
    traceable back to that source text (see brand_extraction.py's
    validation, reusing blueprint_validator.py's numeric-grounding check)."""

    __tablename__ = "company_brands"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    brand_name: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str | None] = mapped_column(String, nullable=True)
    ownership: Mapped[str | None] = mapped_column(String, nullable=True)  # "owned" | "licensed"
    market_share_pct: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    market_share_context: Mapped[str | None] = mapped_column(String, nullable=True)  # e.g. "in Kerala", "of liquid dishwash"
    license_expiry: Mapped[str | None] = mapped_column(String, nullable=True)
    source_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="SCREENER")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("company_brands_company_idx", "company_id"),
        UniqueConstraint("company_id", "brand_name", name="company_brands_company_brand_uq"),
    )


class ConcallTopicSentiment(Base):
    """Per-topic management tone — Premium PDF System, Stage B2
    (2026-09-14). A controlled vocabulary of topics (not the freeform
    concall-guidance metrics ManagementGuidance already tracks) — see
    guidance_extraction.py's _TOPIC_SENTIMENT list. One row per
    transcript+topic actually discussed; a topic never brought up in a
    given call has no row (never fabricated as "Neutral")."""

    __tablename__ = "concall_topic_sentiment"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    transcript_id: Mapped[str] = mapped_column(
        String, ForeignKey("concall_transcripts.id", ondelete="CASCADE"), nullable=False
    )
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    topic: Mapped[str] = mapped_column(String, nullable=False)
    sentiment: Mapped[str] = mapped_column(String, nullable=False)  # POSITIVE | NEUTRAL | NEGATIVE | MIXED
    evidence_utterance_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("concall_utterances.id", ondelete="SET NULL"), nullable=True
    )
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("concall_topic_sentiment_transcript_idx", "transcript_id"),
        Index("concall_topic_sentiment_company_idx", "company_id"),
        UniqueConstraint("transcript_id", "topic", name="concall_topic_sentiment_transcript_topic_uq"),
    )


class ConcallHighlight(Base):
    """Results & Concall Highlights narrative bullets — one set per
    transcript. `source="ARTHNEETI"` (2026-09-15 user directive: prefer
    arthneeti.com's already-AI-generated highlights over paying for our own
    LLM pass to re-derive the same narrative) when arthneeti.com has a
    matching page for this company+quarter; `source="GENERATED"` — a
    deterministic Python synthesis from our own already-extracted
    ConcallTopicSentiment/ManagementGuidance rows, no LLM call — when it
    doesn't (company not covered, slug/page not found, fetch failed).
    Never both: one row per transcript, whichever source actually produced
    it."""

    __tablename__ = "concall_highlights"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    transcript_id: Mapped[str] = mapped_column(
        String, ForeignKey("concall_transcripts.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str] = mapped_column(String, nullable=False)  # ARTHNEETI | GENERATED
    sections: Mapped[list] = mapped_column(JSON, nullable=False)  # [{"heading": str, "bullets": [str, ...]}]
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("concall_highlights_company_idx", "company_id"),
    )


class ForwardEstimate(Base):
    """Consensus EPS/revenue estimates and growth estimates, by period
    ("0q"/"+1q"/"0y"/"+1y"/"LTG") — Yahoo Finance analysts, 2026-09-13.
    Nothing like this existed in the platform before this."""

    __tablename__ = "forward_estimates"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    metric_type: Mapped[str] = mapped_column(String, nullable=False)
    period_label: Mapped[str] = mapped_column(String, nullable=False)
    avg: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    low: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    high: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    num_analysts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    growth_pct: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="YAHOO_FINANCE")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("forward_estimates_company_idx", "company_id"),
        UniqueConstraint("company_id", "metric_type", "period_label", name="forward_estimates_uq"),
    )


class InsiderActivity(Base):
    """Dated, named insider transactions — Yahoo Finance, 2026-09-13.
    Distinct from Stage 3's NSE shareholding-pattern data (aggregate %,
    not individual transactions)."""

    __tablename__ = "insider_activity"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    transaction_date: Mapped[str] = mapped_column(String, nullable=False)
    insider_name: Mapped[str | None] = mapped_column(String, nullable=True)
    position: Mapped[str | None] = mapped_column(String, nullable=True)
    transaction_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    shares: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    ownership_type: Mapped[str | None] = mapped_column(String, nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="YAHOO_FINANCE")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("insider_activity_company_idx", "company_id", "transaction_date"),
        UniqueConstraint("company_id", "transaction_date", "insider_name", "shares", name="insider_activity_uq"),
    )


class CorporateAction(Base):
    """Dividend/split history — Yahoo Finance, 2026-09-13."""

    __tablename__ = "corporate_actions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    action_date: Mapped[str] = mapped_column(String, nullable=False)
    action_type: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[float] = mapped_column(Numeric(20, 6), nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False, default="YAHOO_FINANCE")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("corporate_actions_company_idx", "company_id", "action_date"),
        UniqueConstraint("company_id", "action_date", "action_type", name="corporate_actions_uq"),
    )


class CompanyNews(Base):
    """Recent news headlines with source attribution — Yahoo Finance,
    2026-09-13 (Yahoo aggregates from Reuters and other wire services)."""

    __tablename__ = "company_news"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    headline: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider: Mapped[str | None] = mapped_column(String, nullable=True)
    url: Mapped[str | None] = mapped_column(String, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="YAHOO_FINANCE")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("company_news_company_idx", "company_id", "published_at"),
        UniqueConstraint("company_id", "url", name="company_news_uq"),
    )


class EarningsCalendar(Base):
    """Next earnings date + expected EPS/revenue range — "future schedules,"
    Yahoo Finance, 2026-09-13. One row per company, upserted."""

    __tablename__ = "earnings_calendar"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    next_earnings_date: Mapped[str | None] = mapped_column(String, nullable=True)
    ex_dividend_date: Mapped[str | None] = mapped_column(String, nullable=True)
    expected_eps_avg: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    expected_eps_low: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    expected_eps_high: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    expected_revenue_avg: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    expected_revenue_low: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    expected_revenue_high: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False, default="YAHOO_FINANCE")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MetricDataPoint(Base):
    """Append-only provenance ledger for sector-specific metric values that don't
    come from yfinance (e.g. banking metrics sourced from NSE XBRL filings).

    Conflicting values from different sources are never overwritten — both rows
    are kept and `get_authoritative_value()` resolves by source_tier at read time.
    See sector_frameworks/banking.md section 20-26 for the source hierarchy this
    schema implements.
    """

    __tablename__ = "fa_metric_data_points"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    metric_key: Mapped[str] = mapped_column(String, nullable=False)          # e.g. "casa_ratio"
    period: Mapped[str] = mapped_column(String, nullable=False)              # e.g. "2026-Q1", "FY2026"
    value: Mapped[float] = mapped_column(Numeric(20, 6), nullable=False)
    unit: Mapped[str] = mapped_column(String, nullable=False)                # "%", "bps", "x", "cr"
    statement_type: Mapped[str] = mapped_column(String, nullable=False, default="STANDALONE")
    # STANDALONE | CONSOLIDATED — a distinct axis from source/tier. Every BSE/NSE-sourced
    # row is standalone by construction (both extraction prompts say so explicitly);
    # Screener.in-sourced rows can be either, so a query must pick one rather than let
    # two genuinely different numbers for the same metric_key/period silently compete.

    source: Mapped[str] = mapped_column(String, nullable=False)
    # RBI | BSE_RESULTS_API | BSE_FILING_OCR | NSE_ANNUAL_REPORT | NSE_XBRL | COMPANY_IR | SCREENER | MONEYCONTROL | CALCULATED | MANUAL
    source_tier: Mapped[int] = mapped_column(Integer, nullable=False)        # 1 (regulatory/exchange) .. 5
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    source_document: Mapped[str | None] = mapped_column(String, nullable=True)
    source_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    reported_or_calculated: Mapped[str] = mapped_column(String, nullable=False)
    # REPORTED | CALCULATED | DERIVED | ESTIMATED
    calculation_formula: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[str] = mapped_column(String, nullable=False)          # HIGH | MEDIUM | LOW
    raw_reported_value: Mapped[str | None] = mapped_column(String, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("fa_metric_points_company_metric_idx", "company_id", "metric_key", "statement_type"),
        Index("fa_metric_points_company_metric_period_idx", "company_id", "metric_key", "period", "statement_type"),
    )


class AnalysisStage(Base):
    __tablename__ = "fa_analysis_stages"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    analysis_id: Mapped[str] = mapped_column(
        String, ForeignKey("fa_analyses.id", ondelete="CASCADE"), nullable=False
    )
    stage_name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="PENDING")
    # PENDING | RUNNING | COMPLETED | FAILED | SKIPPED
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("fa_stages_analysis_idx", "analysis_id"),
    )


### `StockClassification` (`fa_stock_classification`, migration 0006) removed
### 2026-09-17 (migration 0028 drops the table). It was a separate ~1610-row
### shadow copy of the same sector/industry/basic_industry/macro_sector data
### now carried directly on `Stock` — `stocks` was expanded to the same
### ~1610-company universe and became the single source of truth, so the
### second copy (and the manual sync scripts that used to keep it aligned)
### was retired rather than maintained forever. See `app/routes/screens/screening.py`
### and `app/fundamental/sectors/classification_map.py` for the callers that used to
### depend on this table; both now read `Stock` directly.


class PlScoreComponents(Base):
    """M1-M5 weighted P&L Master Score, one row per (company, period,
    statement_type, algorithm_version) — P&L Analysis Engine, Milestone 3
    (`app/fundamental/calculations/pl_intelligence/scoring.py`). Point-in-time
    persisted (unlike `pnl_engine.py`'s compute-on-read pattern) so a score
    stays reproducible under its `algorithm_version` even as the ledger
    grows — see migration 0027's docstring."""

    __tablename__ = "pl_score_components"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    period: Mapped[str] = mapped_column(String, nullable=False)
    statement_type: Mapped[str] = mapped_column(String, nullable=False, default="CONSOLIDATED")
    m1_sector_margin_percentile: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    m1_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    m2_margin_headroom: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    m2_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    m3_revenue_doubling_years: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    m3_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    m4_eqi: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    m4_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    m5_csr: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    m5_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    master_pl_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    classification: Mapped[str | None] = mapped_column(String, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String, nullable=False)
    data_version: Mapped[str | None] = mapped_column(String, nullable=True)
    peer_group_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("pl_score_components_company_idx", "company_id"),
        UniqueConstraint(
            "company_id", "period", "statement_type", "algorithm_version",
            name="pl_score_components_company_period_version_uq",
        ),
    )


class PlDiagnostics(Base):
    """One row per fired rule-based flag (`app/fundamental/calculations/
    pl_intelligence/rules.py`), P&L Analysis Engine Milestone 3."""

    __tablename__ = "pl_diagnostics"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    period: Mapped[str] = mapped_column(String, nullable=False)
    flag: Mapped[str] = mapped_column(String, nullable=False)
    severity: Mapped[str | None] = mapped_column(String, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("pl_diagnostics_company_idx", "company_id"),
    )


class PlTrends(Base):
    """Margin-trend snapshot (spec Stage 4-7) — P&L Analysis Engine
    Milestone 3."""

    __tablename__ = "pl_trends"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    period: Mapped[str] = mapped_column(String, nullable=False)
    statement_type: Mapped[str] = mapped_column(String, nullable=False, default="CONSOLIDATED")
    gross_margin: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    gross_margin_confidence: Mapped[str] = mapped_column(String, nullable=False, default="LOW")
    ebitda_margin: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    ebit_margin: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    pat_margin: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    margin_direction: Mapped[str | None] = mapped_column(String, nullable=True)
    revenue_doubling_years: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    pat_doubling_years: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("pl_trends_company_idx", "company_id"),
    )


class PlStructuralAnalysis(Base):
    """Standalone-vs-consolidated + conglomerate/SOTP flags (spec Stage
    8-9, 24) — P&L Analysis Engine Milestone 3."""

    __tablename__ = "pl_structural_analysis"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    period: Mapped[str] = mapped_column(String, nullable=False)
    csr: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    csr_band: Mapped[str | None] = mapped_column(String, nullable=True)
    subsidiary_revenue_share: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    is_conglomerate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    segment_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    segment_sector_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sotp_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    algorithm_version: Mapped[str] = mapped_column(String, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("pl_structural_analysis_company_idx", "company_id"),
    )


class PlIncomeQuality(Base):
    """EQI + aggregate non-core income ratios (spec Stage 10-11) — P&L
    Analysis Engine Milestone 3."""

    __tablename__ = "pl_income_quality"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    period: Mapped[str] = mapped_column(String, nullable=False)
    eqi: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    core_operating_income: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    total_income: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    other_income_to_pat_pct: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    non_core_decomposition_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    algorithm_version: Mapped[str] = mapped_column(String, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("pl_income_quality_company_idx", "company_id"),
    )


class BieAssumptionOverride(Base):
    """An analyst's override of one model assumption (app/fundamental/bie, phase 4.5).
    Rows are never updated in place: changing or resetting an override sets
    `superseded_at` on the old row and, for a change, inserts a new one, so
    the table is also the audit trail. The system's own estimate is not
    stored here — it is recomputed on every run and shown beside the
    override. Only a person writes to this table; no model output does."""

    __tablename__ = "bie_assumption_overrides"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    company_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    scenario: Mapped[str] = mapped_column(String, nullable=False)  # All | Bear | Base | Bull
    unit: Mapped[str] = mapped_column(String, nullable=False)  # segment name, or "Company"
    metric: Mapped[str] = mapped_column(String, nullable=False)
    fiscal_year: Mapped[int | None] = mapped_column(Integer, nullable=True)  # year the FY ends; None = every forecast year
    value: Mapped[float] = mapped_column(Numeric(20, 6), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_url: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[str] = mapped_column(String, nullable=False, default="MEDIUM")
    created_by: Mapped[str] = mapped_column(String, nullable=False, default="analyst")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (Index("bie_overrides_company_idx", "company_id", "superseded_at"),)


# ── Technical screener tables ────────────────────────────────────────────────
# Moved here from the separate Stock screener app (2026-10-05) when the two
# apps were merged; `app/technical/` is their only reader and writer. The
# tables already existed in the shared database — migration 0037 only creates
# them on a database that never ran the old app.

class Universe(Base):
    __tablename__ = "universes"

    id: Mapped[str] = mapped_column(String, primary_key=True)           # NIFTY_50
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_built_in: Mapped[bool] = mapped_column("is_built_in", Boolean, default=False, nullable=False)
    stock_count: Mapped[int] = mapped_column("stock_count", Integer, default=0, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column("last_synced_at", DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column("updated_at", DateTime(timezone=True), nullable=False)


class UniverseMembership(Base):
    __tablename__ = "universe_memberships"

    universe_id: Mapped[str] = mapped_column(
        "universe_id", String, ForeignKey("universes.id", ondelete="CASCADE"), nullable=False
    )
    stock_id: Mapped[str] = mapped_column(
        "stock_id", String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    added_at: Mapped[datetime] = mapped_column("added_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        PrimaryKeyConstraint("universe_id", "stock_id"),
        Index("universe_memberships_universe_idx", "universe_id"),
        Index("universe_memberships_stock_idx", "stock_id"),
    )


class IndicatorDefinition(Base):
    __tablename__ = "indicator_definitions"

    id: Mapped[str] = mapped_column(String, primary_key=True)           # RSI_14, BB_20_2
    name: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)       # MOMENTUM | TREND | VOLATILITY | VOLUME
    parameters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)


class ScreenDefinition(Base):
    __tablename__ = "screen_definitions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    dsl_expression: Mapped[dict] = mapped_column("dsl_expression", JSON, nullable=False)
    universe_id: Mapped[str | None] = mapped_column(
        "universe_id", String, ForeignKey("universes.id", ondelete="SET NULL"), nullable=True
    )
    sort_field: Mapped[str | None] = mapped_column("sort_field", String, nullable=True)
    sort_direction: Mapped[str] = mapped_column("sort_direction", String, default="DESC")
    max_results: Mapped[int] = mapped_column("max_results", Integer, default=50)
    is_active: Mapped[bool] = mapped_column("is_active", Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column("updated_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("screen_definitions_name_idx", "name"),
    )


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    llm_provider: Mapped[str | None] = mapped_column("llm_provider", String, nullable=True)
    llm_model: Mapped[str | None] = mapped_column("llm_model", String, nullable=True)
    message_count: Mapped[int] = mapped_column("message_count", Integer, default=0, nullable=False)
    last_active_at: Mapped[datetime] = mapped_column("last_active_at", DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)
    # Whose conversation it is. Chats from before accounts have none and are shown to admins only.
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=True, index=True)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        "session_id", String, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String, nullable=False)           # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    llm_intent_type: Mapped[str | None] = mapped_column("llm_intent_type", String, nullable=True)
    correlated_screen_id: Mapped[str | None] = mapped_column(
        "correlated_screen_id", String, ForeignKey("screen_definitions.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("chat_messages_session_idx", "session_id"),
    )


class IndexCategory(Base):
    __tablename__ = "index_categories"

    id: Mapped[str] = mapped_column(String, primary_key=True)           # BROAD_MARKET, SECTORAL, etc.
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column("updated_at", DateTime(timezone=True), nullable=False)


class NiftyIndex(Base):
    __tablename__ = "nifty_indices"

    id: Mapped[str] = mapped_column(String, primary_key=True)           # slug: "nifty-50", "nifty-bank"
    index_name: Mapped[str] = mapped_column(String, nullable=False)     # "Nifty 50", "Nifty Bank"
    index_code: Mapped[str] = mapped_column(String, nullable=False)     # same as id — slug form
    category_id: Mapped[str] = mapped_column(
        String, ForeignKey("index_categories.id", ondelete="RESTRICT"), nullable=False
    )
    source_url: Mapped[str | None] = mapped_column(String, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column("updated_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("index_code", name="nifty_indices_index_code_uniq"),
        Index("nifty_indices_category_idx", "category_id"),
    )


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)         # RUNNING/SUCCESS/PARTIAL_SUCCESS/FAILED
    dry_run: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    files_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    files_downloaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    files_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_read: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_removed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_unchanged: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    change_report: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ingestion_runs_started_at_idx", "started_at"),
        Index("ingestion_runs_status_idx", "status"),
    )


class SourceFile(Base):
    __tablename__ = "source_files"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    source_url: Mapped[str] = mapped_column(String, nullable=False)
    index_id: Mapped[str] = mapped_column(
        String, ForeignKey("nifty_indices.id", ondelete="RESTRICT"), nullable=False
    )
    ingestion_run_id: Mapped[str] = mapped_column(
        String, ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False
    )
    file_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_status: Mapped[str] = mapped_column(String, nullable=False)   # PENDING/OK/SKIPPED/ERROR
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("source_files_index_idx", "index_id"),
        Index("source_files_run_idx", "ingestion_run_id"),
    )


class StagingIndexConstituent(Base):
    __tablename__ = "staging_index_constituents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ingestion_run_id: Mapped[str] = mapped_column(
        String, ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False
    )
    index_id: Mapped[str] = mapped_column(String, nullable=False)
    raw_symbol: Mapped[str] = mapped_column(String, nullable=False)
    raw_company_name: Mapped[str | None] = mapped_column(String, nullable=True)
    raw_isin: Mapped[str | None] = mapped_column(String, nullable=True)
    resolved_stock_id: Mapped[str | None] = mapped_column(String, nullable=True)
    weight: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    validation_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("staging_ic_run_idx", "ingestion_run_id"),
        Index("staging_ic_index_idx", "index_id"),
    )


class IndexConstituent(Base):
    __tablename__ = "index_constituents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    index_id: Mapped[str] = mapped_column(
        String, ForeignKey("nifty_indices.id", ondelete="CASCADE"), nullable=False
    )
    stock_id: Mapped[str] = mapped_column(
        String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False
    )
    weight: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    ingestion_run_id: Mapped[str] = mapped_column(
        String, ForeignKey("ingestion_runs.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column("created_at", DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("index_constituents_stock_idx", "stock_id"),
        Index("index_constituents_index_idx", "index_id"),
        Index("index_constituents_effective_idx", "effective_from", "effective_to"),
        Index("index_constituents_index_stock_idx", "index_id", "stock_id"),
        UniqueConstraint("index_id", "stock_id", "effective_from", name="ic_index_stock_from_uniq"),
    )


class DataProvenanceLog(Base):
    __tablename__ = "data_provenance_log"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    stock_id: Mapped[str | None] = mapped_column(
        "stock_id", String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=True
    )
    correlation_id: Mapped[str] = mapped_column("correlation_id", String, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    provider: Mapped[str] = mapped_column(String, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column("retrieved_at", DateTime(timezone=True), nullable=False)
    timeframe: Mapped[str | None] = mapped_column(String, nullable=True)
    cache_hit: Mapped[bool] = mapped_column("cache_hit", Boolean, nullable=False)
    cache_key: Mapped[str | None] = mapped_column("cache_key", String, nullable=True)
    parameters: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        Index("data_provenance_correlation_idx", "correlation_id"),
        Index("data_provenance_stock_idx", "stock_id"),
        Index("data_provenance_retrieved_at_idx", "retrieved_at"),
    )


# ── Price store ──────────────────────────────────────────────────────────────
# Daily history kept on disk so relative strength, drawdown, volatility and the
# technical score read one consistent series instead of calling Yahoo per
# request. See app/prices/.

class IntradayBar(Base):
    """A 5- or 60-minute candle inside NSE's 09:15–15:30 session (migration 0070). NSE candles are recorded by the
    app from NSE's minute feed (app/technical/bollinger/recorder.py); Yahoo candles fill the past (app/technical/bollinger/backfill.py)."""

    __tablename__ = "intraday_bars"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    interval: Mapped[str] = mapped_column(String(4), nullable=False)
    bar_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    open: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source: Mapped[str] = mapped_column(String(8), nullable=False)
    samples: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cum_volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    partial: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    __table_args__ = (
        PrimaryKeyConstraint("stock_id", "interval", "bar_start"),
        Index("intraday_bars_start_idx", "interval", "bar_start"),
    )


class BbIntradayWatch(Base):
    """Stocks beyond Nifty 500 that get intraday candles: flagged by the daily Bollinger scan or opened by the user."""

    __tablename__ = "bb_intraday_watch"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    reason: Mapped[str] = mapped_column(String, nullable=False)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class PriceBar(Base):
    """One trading day of one stock. `close` is adjusted for splits and bonus
    issues only (what a chart shows); `adj_close` is also adjusted for
    dividends and is the series every return is computed from."""

    __tablename__ = "price_bars_daily"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    bar_date: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    high: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    low: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    close: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    adj_close: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        PrimaryKeyConstraint("stock_id", "bar_date"),
        Index("price_bars_daily_date_idx", "bar_date"),
    )


class IndexBar(Base):
    """One trading day of one NSE index, exactly as NSE publishes it in its
    daily index file — including the index's own P/E, P/B and dividend yield."""

    __tablename__ = "index_bars_daily"

    index_name: Mapped[str] = mapped_column(String, nullable=False)
    bar_date: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    high: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    low: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    close: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    turnover_cr: Mapped[float | None] = mapped_column(Numeric(18, 2), nullable=True)
    pe: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    pb: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    div_yield: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    source_url: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        PrimaryKeyConstraint("index_name", "bar_date"),
        Index("index_bars_daily_date_idx", "bar_date"),
    )


# ── Stock Quality framework scores ───────────────────────────────────────────

class FrameworkScore(Base):
    """One row per stock, per day, per basis — the framework's separate scores
    (app/fundamental/framework/). Rows are kept, not overwritten across days, because
    Quality Momentum (framework section 10) needs the score as it stood 6 and
    12 months ago. `basis` is QUICK (Yahoo statements, whole universe) or FULL
    (after a full analysis); a reader prefers FULL when both exist.

    Each score column is filled by the phase that builds it and is NULL until
    then; `detail` holds the inputs behind every score, keyed by score name."""

    __tablename__ = "fw_scores"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    basis: Mapped[str] = mapped_column(String, nullable=False)
    quality: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    business_quality: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    fundamental: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    quantitative: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    relative_strength: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    technical: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    valuation: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    valuation_view: Mapped[str | None] = mapped_column(String, nullable=True)
    trend: Mapped[str | None] = mapped_column(String, nullable=True)
    # Quality Momentum (section 10): change against 6 and 12 months ago, and its direction
    quality_change_6m: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    quality_change_12m: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    quality_direction: Mapped[str | None] = mapped_column(String, nullable=True)
    classification: Mapped[str | None] = mapped_column(String, nullable=True)
    action: Mapped[str | None] = mapped_column(String, nullable=True)
    sector_framework: Mapped[str | None] = mapped_column(String, nullable=True)
    latest_fy: Mapped[str | None] = mapped_column(String, nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reconstructed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        PrimaryKeyConstraint("stock_id", "as_of", "basis"),
        Index("fw_scores_as_of_idx", "as_of"),
        Index("fw_scores_fundamental_idx", "fundamental"),
        Index("fw_scores_quality_idx", "quality"),
    )


# ── Portfolio (framework sections 12-14) ─────────────────────────────────────

class PortfolioHolding(Base):
    """One holding as last read from its source. A sync from Kite (or a CSV
    upload) replaces that source's rows; MANUAL rows are only changed by hand.
    `asset_class` is EQUITY, EQUITY_FUND, DEBT, GOLD, CASH, INTERNATIONAL, CRYPTO or OTHER.
    GLOBAL rows are US shares and crypto (app/portfolio/global_assets.py), priced from Yahoo."""

    __tablename__ = "pf_holdings"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)          # KITE | KITE_MF | KITE_CASH | ZERODHA_SECONDARY (secondary demat, from Console) | DHAN | UPSTOX | GROWW | *_CSV | CSV | MANUAL | GLOBAL | INDMONEY
    stock_id: Mapped[str | None] = mapped_column(String, ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[str | None] = mapped_column(String, nullable=True)
    isin: Mapped[str | None] = mapped_column(String, nullable=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    asset_class: Mapped[str] = mapped_column(String, nullable=False)
    class_basis: Mapped[str | None] = mapped_column(String, nullable=True)  # how asset_class was decided
    quantity: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    avg_price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    last_price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    value: Mapped[float] = mapped_column(Numeric(20, 2), nullable=False)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (Index("pf_holdings_user_source_idx", "user_id", "source"),)


class PortfolioSettings(Base):
    """A person's own limits and targets. Nothing is judged against a target they have not set."""

    __tablename__ = "pf_settings"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True)
    settings: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PortfolioConnection(Base):
    """How one person reaches one source of their holdings: their own Kite Connect app (key,
    secret and the day's session), a Dhan / Upstox / Groww token, or a Google Sheet tradebook.
    Every secret is sealed by app/auth/vault.py; only its last characters are ever shown."""

    __tablename__ = "pf_connections"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True)
    kind: Mapped[str] = mapped_column(String, primary_key=True)   # KITE | DHAN | UPSTOX | GROWW | GSHEET | INDMONEY
    api_key: Mapped[str | None] = mapped_column(String, nullable=True)        # sealed
    api_secret: Mapped[str | None] = mapped_column(String, nullable=True)     # sealed
    token: Mapped[str | None] = mapped_column(String, nullable=True)          # sealed: Kite's day session, or the broker's access token
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    account_id: Mapped[str | None] = mapped_column(String, nullable=True)     # e.g. the Zerodha client ID
    account_name: Mapped[str | None] = mapped_column(String, nullable=True)
    url: Mapped[str | None] = mapped_column(String, nullable=True)            # Google Sheet link
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_import_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_import: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String, nullable=True)


class PortfolioTrade(Base):
    """One executed trade from a person's tradebook (Zerodha console CSV, their Google Sheet,
    Kite's day trades, or the old dashboard). The trade analytics are built from these."""

    __tablename__ = "pf_trades"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False)
    stock_id: Mapped[str | None] = mapped_column(String, ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    isin: Mapped[str | None] = mapped_column(String, nullable=True)
    exchange: Mapped[str | None] = mapped_column(String, nullable=True)
    segment: Mapped[str | None] = mapped_column(String, nullable=True)
    series: Mapped[str | None] = mapped_column(String, nullable=True)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    trade_type: Mapped[str] = mapped_column(String, nullable=False)   # BUY | SELL
    quantity: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    price: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    trade_id: Mapped[str | None] = mapped_column(String, nullable=True)
    order_id: Mapped[str | None] = mapped_column(String, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=False)       # TRADEBOOK_CSV | GSHEET | KITE | OLD_DASHBOARD
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    import_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pf_imports.id", ondelete="SET NULL"), nullable=True)   # the upload that brought it
    auction: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    __table_args__ = (Index("pf_trades_user_date_idx", "user_id", "trade_date"),)


class NseBhavcopy(Base):
    """One symbol's session from NSE's full bhavcopy (sec_bhavdata_full): official prices, traded
    quantity, turnover, trades and delivery. Unadjusted, as NSE publishes it; prev_close is NSE's own
    (adjusted on an ex-date). Read by app/markets/daily/ for the Daily Market Intelligence page."""

    __tablename__ = "nse_bhavcopy_daily"

    bar_date: Mapped[date] = mapped_column(Date, primary_key=True)
    symbol: Mapped[str] = mapped_column(String, primary_key=True)
    series: Mapped[str] = mapped_column(String, primary_key=True)
    stock_id: Mapped[str | None] = mapped_column(String, ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True)
    prev_close: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    open: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    high: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    low: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    close: Mapped[float] = mapped_column(Numeric(16, 4), nullable=False)
    avg_price: Mapped[float | None] = mapped_column(Numeric(16, 4), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    turnover_lacs: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    trades: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    deliv_qty: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    deliv_pct: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PortfolioImport(Base):
    """One Kite tradebook upload: what it held, what was new, what was skipped or rejected, and the
    per-stock reconciliation report. An import can be undone (its trades removed)."""

    __tablename__ = "pf_imports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)             # COMPLETED | FAILED | UNDONE
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conflict_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    exception_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_trade_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_trade_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PortfolioTradeConflict(Base):
    """A trade ID already stored that arrived again with different details: flagged for the person to
    check, never overwritten."""

    __tablename__ = "pf_trade_conflicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    import_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pf_imports.id", ondelete="CASCADE"), nullable=True)
    trade_pk: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("pf_trades.id", ondelete="CASCADE"), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String, nullable=True)
    trade_id: Mapped[str] = mapped_column(String, nullable=False)
    symbol: Mapped[str | None] = mapped_column(String, nullable=True)
    differences: Mapped[dict] = mapped_column(JSON, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution: Mapped[str | None] = mapped_column(String, nullable=True)


class PortfolioOpeningLot(Base):
    """Shares acquired outside the imported tradebook: an IPO allotment, a holding from before it, a
    transfer from another broker, a corporate action. Never a trade. No price means PENDING COST
    BASIS: matched to sales, but left out of realised P&L and tax until the cost is entered."""

    __tablename__ = "pf_opening_lots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    isin: Mapped[str | None] = mapped_column(String, nullable=True)
    stock_id: Mapped[str | None] = mapped_column(String, ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True)
    source_type: Mapped[str] = mapped_column(String, nullable=False)        # IPO | EXISTING | TRANSFER | CORPORATE_ACTION | OTHER
    quantity: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    acquired_on: Mapped[date] = mapped_column(Date, nullable=False)
    credited_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    proposal: Mapped[dict | None] = mapped_column(JSON, nullable=True)   # where an approved proposal's values came from (review.py)


class PortfolioCorporateEvent(Base):
    """A rename, demerger, merger, delisting or buyback that changed a person's holdings outside the tradebook.
    AUTO rows are proposals (review.py); only APPROVED ones reach FIFO, P&L and tax (trade_analytics.load)."""

    __tablename__ = "pf_corporate_events"
    __table_args__ = (UniqueConstraint("user_id", "event_type", "symbol", "effective_on", name="uq_pf_event"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String, nullable=False)          # RENAME | DEMERGER | MERGER | DELISTING | BUYBACK
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    isin: Mapped[str | None] = mapped_column(String, nullable=True)
    new_symbol: Mapped[str | None] = mapped_column(String, nullable=True)
    new_isin: Mapped[str | None] = mapped_column(String, nullable=True)
    effective_on: Mapped[date] = mapped_column(Date, nullable=False)
    ratio: Mapped[float | None] = mapped_column(Numeric(20, 6), nullable=True)
    cost_share: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    quantity: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="PROPOSED", server_default="PROPOSED")
    source: Mapped[str] = mapped_column(String, nullable=False, default="USER", server_default="USER")
    evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    notes: Mapped[str | None] = mapped_column(String, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PortfolioEventAudit(Base):
    __tablename__ = "pf_event_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(Integer, ForeignKey("pf_corporate_events.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)              # CREATE | UPDATE | APPROVE | REJECT | DELETE
    before: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PortfolioOpeningLotAudit(Base):
    __tablename__ = "pf_opening_lot_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lot_id: Mapped[int] = mapped_column(Integer, ForeignKey("pf_opening_lots.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)              # CREATE | UPDATE | DELETE
    before: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PortfolioFifoAllocation(Base):
    """How one sale was matched, first in, first out: to a purchase, an opening lot, or (the part with no
    lot left) unmatched. Rebuilt from the trades and opening lots after every change (fifo_ledger.py)."""

    __tablename__ = "pf_fifo_allocations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False)
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    sell_trade_pk: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("pf_trades.id", ondelete="CASCADE"), nullable=True)
    sale_kind: Mapped[str] = mapped_column(String, nullable=False, default="SALE", server_default="SALE")   # SALE | TRANSFER_OUT | DELISTING | BUYBACK (an approved event's disposal)
    transfer_lot_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pf_opening_lots.id", ondelete="CASCADE"), nullable=True)
    lot_kind: Mapped[str] = mapped_column(String, nullable=False)           # TRADE | OPENING | UNMATCHED
    buy_trade_pk: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("pf_trades.id", ondelete="CASCADE"), nullable=True)
    opening_lot_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pf_opening_lots.id", ondelete="CASCADE"), nullable=True)
    sell_date: Mapped[date] = mapped_column(Date, nullable=False)
    buy_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    buy_price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    sell_price: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    cost: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    proceeds: Mapped[float] = mapped_column(Numeric(20, 2), nullable=False)
    realised: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    holding_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    event_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pf_corporate_events.id", ondelete="CASCADE"), nullable=True)   # 0089


class PortfolioFifoRebuild(Base):
    __tablename__ = "pf_fifo_rebuilds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String, nullable=False)
    allocations: Mapped[int] = mapped_column(Integer, nullable=False)
    changed_symbols: Mapped[list | None] = mapped_column(JSON, nullable=True)


class PortfolioKiteDay(Base):
    """A trading day whose trades were read from Kite (the person was logged in that day). Kite's API
    gives only the current day's trades, so these days, plus what uploaded tradebooks cover, are the
    days the trade history is complete for."""

    __tablename__ = "pf_kite_days"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    trades: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PortfolioPosition(Base):
    """A person's open positions as Kite last reported them (day and overnight); replaced on every import."""

    __tablename__ = "pf_positions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    stock_id: Mapped[str | None] = mapped_column(String, ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    exchange: Mapped[str | None] = mapped_column(String, nullable=True)
    product: Mapped[str | None] = mapped_column(String, nullable=True)   # CNC | MIS | NRML
    quantity: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    overnight_quantity: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    average_price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    last_price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    close_price: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    pnl: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    realised: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    unrealised: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    day_buy_quantity: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    day_sell_quantity: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)


# ── NSE MCP ──────────────────────────────────────────────────────────────────

class NseCorporateAction(Base):
    """A corporate action exactly as NSE lists it (app/ingestion/nse_mcp/). Kept apart
    from `corporate_actions` (Yahoo's list, which the older reports read with
    Yahoo's conventions). `adjustment_factor` is NSE's: 0.5 for a 1:1 bonus,
    0.2 for a 10-to-2 split, 1.0 for anything that does not change the share
    count. `dividend_per_share` is read from NSE's own purpose text."""

    __tablename__ = "nse_corporate_actions"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    action_type: Mapped[str] = mapped_column(String, nullable=False)   # SPLIT | BONUS | DIVIDEND | OTHER
    adjustment_factor: Mapped[float] = mapped_column(Numeric(14, 8), nullable=False, default=1.0)
    dividend_per_share: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (PrimaryKeyConstraint("stock_id", "ex_date", "purpose"),)


# ── Risk: regulatory record and credit ratings (app/fundamental/risk/) ──────────────────

class SebiOrder(Base):
    """One order from SEBI's enforcement listing (sebi.gov.in → Enforcement →
    Orders), exactly as SEBI titles it. `kind` is read from the title
    (FINAL / INTERIM / ORDER / ADJUDICATION / SETTLEMENT / EXEMPTION /
    REVOCATION / CORRIGENDUM / RECOVERY / COURT / RTI_APPEAL / OTHER).
    `outcome` is read from the operative part of the order itself — only for
    orders that name a listed company — DIRECTIONS (restraint, debarment,
    disgorgement) / COMPLIANCE (directions to do something) / PENALTY /
    DISPOSED / UNKNOWN. `penalty_rs`: the largest amount in that part."""

    __tablename__ = "sebi_orders"

    url: Mapped[str] = mapped_column(String, primary_key=True)
    order_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    pdf_url: Mapped[str | None] = mapped_column(String, nullable=True)
    outcome: Mapped[str | None] = mapped_column(String, nullable=True)
    outcome_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    penalty_rs: Mapped[float | None] = mapped_column(Numeric(18, 2), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SebiOrderMatch(Base):
    """A listed company named in a SEBI order's title. `role`: NAMED (the
    company is the matter), GROUP ("in the matter of X Group companies"),
    MATTER (the order is against others in the company's matter), SCRIP
    (trading in the company's shares — the company is the venue, not the
    party). `company_in_operative`: the company's own name appears in the
    order's directions or penalty part, the running page footer removed
    (None until the order is read)."""

    __tablename__ = "sebi_order_matches"

    order_url: Mapped[str] = mapped_column(String, ForeignKey("sebi_orders.url", ondelete="CASCADE"), nullable=False)
    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String, nullable=False)
    matched_name: Mapped[str] = mapped_column(String, nullable=False)
    company_in_operative: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    __table_args__ = (PrimaryKeyConstraint("order_url", "stock_id"),)


class CreditRating(Base):
    """A credit rating letter a company filed with NSE (announcement subject
    "Credit Rating"), read by app/fundamental/risk/rating_text.py. `parsed` is False when
    no rating on the Indian scale could be found in the letter; such a row is
    shown (with its filing link) but never used for a flag."""

    __tablename__ = "credit_ratings"

    filing_url: Mapped[str] = mapped_column(String, primary_key=True)
    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    announced_on: Mapped[date] = mapped_column(Date, nullable=False)
    agency: Mapped[str | None] = mapped_column(String, nullable=True)
    instrument: Mapped[str | None] = mapped_column(String, nullable=True)
    rating: Mapped[str | None] = mapped_column(String, nullable=True)
    short_term: Mapped[str | None] = mapped_column(String, nullable=True)
    outlook: Mapped[str | None] = mapped_column(String, nullable=True)
    action: Mapped[str | None] = mapped_column(String, nullable=True)
    previous_rating: Mapped[str | None] = mapped_column(String, nullable=True)
    previous_outlook: Mapped[str | None] = mapped_column(String, nullable=True)
    rationale_url: Mapped[str | None] = mapped_column(String, nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ── Portfolio: AMFI scheme NAVs (app/portfolio/amfi.py) ──────────────────────

class AmfiNav(Base):
    """One ISIN from AMFI's daily NAVAll.txt (every open- and close-ended
    scheme of every Indian mutual fund). A scheme with a payout and a
    reinvestment ISIN appears twice, once per ISIN. `category` is AMFI's own
    heading ("Open Ended Schemes(Debt Scheme - Liquid Fund)"); `asset_class`
    is the portfolio's class read from it (app/portfolio/amfi.py)."""

    __tablename__ = "amfi_navs"

    isin: Mapped[str] = mapped_column(String, primary_key=True)
    scheme_code: Mapped[str] = mapped_column(String, nullable=False)
    scheme_name: Mapped[str] = mapped_column(String, nullable=False)
    fund_house: Mapped[str | None] = mapped_column(String, nullable=True)
    category: Mapped[str] = mapped_column(String, nullable=False)
    asset_class: Mapped[str] = mapped_column(String, nullable=False)
    class_basis: Mapped[str] = mapped_column(String, nullable=False)
    nav: Mapped[float | None] = mapped_column(Numeric(20, 4), nullable=True)
    nav_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ── Market and macro context (app/markets/macro/) ───────────────────────────────────

class MacroPoint(Base):
    """One observation of one macro or market series. What each series is, its
    unit and its source are in app/markets/macro/catalogue.py."""

    __tablename__ = "macro_points"

    series: Mapped[str] = mapped_column(String, nullable=False)
    on_date: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (PrimaryKeyConstraint("series", "on_date"),)


class FpiSectorFlow(Base):
    """FPI equity money by sector for one fortnight, from NSDL's fortnightly
    sector report. `net_cr` is the net investment in the fortnight ending
    `period_end`; `auc_cr` the assets held at that date. Shown, never scored."""

    __tablename__ = "fpi_sector_flows"

    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    sector: Mapped[str] = mapped_column(String, nullable=False)
    net_cr: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    auc_cr: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (PrimaryKeyConstraint("period_end", "sector"),)


# ── Earnings estimates and market news (Phases F and G) ─────────────────────

class EstimateSnapshot(Base):
    """A stock's consensus EPS estimate on one day, and how it has moved, from
    Yahoo Finance (app/ingestion/estimate_revisions_client.py). `period` is the
    estimate read: "+1y" (next financial year) or "0y" (this one). Kept per day
    so revisions can later be measured from our own history too."""

    __tablename__ = "estimate_snapshots"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    on_date: Mapped[date] = mapped_column(Date, nullable=False)
    period: Mapped[str] = mapped_column(String, nullable=False)
    eps_now: Mapped[float] = mapped_column(Numeric(14, 4), nullable=False)
    eps_30d_ago: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    eps_90d_ago: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    revision_30d_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    revision_90d_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    up_30d: Mapped[int | None] = mapped_column(Integer, nullable=True)
    down_30d: Mapped[int | None] = mapped_column(Integer, nullable=True)
    analysts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (PrimaryKeyConstraint("stock_id", "on_date"),)


class MarketNews(Base):
    """A headline from a publisher's RSS feed (app/ingestion/news_feeds.py).
    `symbols`: listed companies matched in it; each also gets a `company_news`
    row, so it reaches the stock's News tab and the report."""

    __tablename__ = "market_news"

    url: Mapped[str] = mapped_column(String, primary_key=True)
    publisher: Mapped[str] = mapped_column(String, nullable=False)
    headline: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    symbols: Mapped[list | None] = mapped_column(JSON, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ── CANSLIM (app/canslim/) ───────────────────────────────────────────────────

class CanslimScore(Base):
    """A stock's latest CANSLIM read, one row a stock. Each letter is 0-100, or
    null when its data is missing. Its own screen: nothing here feeds the
    framework's scores or decisions. `detail` holds each letter's inputs."""

    __tablename__ = "canslim_scores"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    c: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    a: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    n: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    s: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    l: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    i: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    m: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    letters: Mapped[int] = mapped_column(Integer, nullable=False)
    canslim: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True, index=True)
    peer_quality: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    combined: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    basis: Mapped[str | None] = mapped_column(String, nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ── Results calendar (app/fundamental/results/) ──────────────────────────────────────────

class ResultsCalendar(Base):
    """A board meeting to consider financial results, from NSE's event calendar.
    The stock is re-read the day after. PENDING until the new quarter is on
    Screener; GAVE_UP after five days without it. `quarter`: the latest quarter
    stored when it was last checked."""

    __tablename__ = "results_calendar"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    board_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="PENDING", index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quarter: Mapped[str | None] = mapped_column(String, nullable=True)
    last_tried_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Analysts' consensus for the quarter being reported, read before the meeting (app/fundamental/results/estimates.py)
    eps_estimate: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    eps_low: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    eps_high: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    eps_year_ago: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    eps_analysts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revenue_estimate_cr: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    revenue_year_ago_cr: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    revenue_analysts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimate_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Yahoo's earnings history after the meeting: its actual EPS, on the estimate's basis
    eps_actual_yahoo: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    history_on: Mapped[date | None] = mapped_column(Date, nullable=True)

    __table_args__ = (PrimaryKeyConstraint("stock_id", "board_date"),)


class ResultsBroadcast(Base):
    """When NSE broadcast a company's quarterly results, from NSE's results feeds read by date range
    (app/fundamental/results/broadcasts.py, R13). One row per stock, quarter and basis; the earliest broadcast.
    `broadcast_at` is the IST clock time stored as an aware timestamp."""

    __tablename__ = "results_broadcasts"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)
    quarter_end: Mapped[date] = mapped_column(Date, nullable=False)
    basis: Mapped[str] = mapped_column(String, nullable=False)
    broadcast_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    feed: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (PrimaryKeyConstraint("stock_id", "quarter_end", "basis"),)


# ── Stage analysis (app/technical/stages/) ─────────────────────────────────────────────

class StageScore(Base):
    """A Nifty 500 stock's latest Weinstein stage, one row a stock. Its own screen:
    nothing here feeds the framework's scores. `stage` is null when the evidence
    is too thin, and `reason` says why. `detail` holds every condition and the
    transition checks. `provisional` means the week has not closed yet."""

    __tablename__ = "stage_scores"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    week_end: Mapped[date] = mapped_column(Date, nullable=False)
    provisional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stage: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, index=True)
    sub_stage: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    prev_stage: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    stage_since: Mapped[date | None] = mapped_column(Date, nullable=True)
    weeks_in_stage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_stage: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    close: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    sma30: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    sma10: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    sma_slope_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    sma_distance_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    rs: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    rs_change: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    rs_improving: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    rsi: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    volume_ratio: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    high_52w: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    low_52w: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    high_distance_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    weeks_above_sma: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resistance: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    support: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    opportunity: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    near_breakout: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StageHistory(Base):
    """One row a week for the chart and the stage history. Each week was classified
    from that week and earlier only. Replaced whole on every run, because a split
    or dividend restates adjusted prices. `week_end` is the week's Friday."""

    __tablename__ = "stage_history"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    week_end: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    open: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sma30: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    sma10: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    rs: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    stage: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    sub_stage: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    event: Mapped[str | None] = mapped_column(String, nullable=True)
    provisional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class StageThreshold(Base):
    """An override of one default in app/technical/stages/settings.py."""

    __tablename__ = "stage_thresholds"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[float] = mapped_column(Numeric(10, 3), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StageWatch(Base):
    __tablename__ = "stage_watchlist"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ── Investment convergence (app/convergence/) ────────────────────────────────

class ConvergenceScore(Base):
    """A stock's latest convergence read, one row a stock. `combined` ranks; the
    gates set `classification`. Reads the framework and the Stage Screener and
    feeds neither. `detail` holds the dimensions, gates, reward/risk and assessment."""

    __tablename__ = "convergence_scores"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    method_version: Mapped[str] = mapped_column(String, nullable=False)
    combined: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True, index=True)
    classification: Mapped[str] = mapped_column(String, nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)
    confidence_label: Mapped[str] = mapped_column(String, nullable=False)
    risk_reward: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    upside_pct: Mapped[float | None] = mapped_column(Numeric(10, 1), nullable=True)
    downside_pct: Mapped[float | None] = mapped_column(Numeric(10, 1), nullable=True)
    target: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    invalidation: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ConvergenceHistory(Base):
    """One row a stock a day, kept for good. The framework's latest row is
    overwritten by the daily price refresh, so this is where day-to-day changes last."""

    __tablename__ = "convergence_history"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True, index=True)
    method_version: Mapped[str] = mapped_column(String, nullable=False)
    quality: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    fundamental: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    technical: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    relative_strength: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    valuation: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    stage: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    sub_stage: Mapped[str | None] = mapped_column(String, nullable=True)
    risk_reward: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    combined: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    classification: Mapped[str] = mapped_column(String, nullable=False)


class ConvergenceSetting(Base):
    """An override of one default in app/convergence/settings.py."""

    __tablename__ = "convergence_settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[float] = mapped_column(Numeric(10, 3), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ── Company KPIs (app/fundamental/company_kpis/) ─────────────────────────────────────────

class CompanyDeck(Base):
    """One company's quarterly filing and how reading it went, one row a quarter, so
    each quarter is read once. Reference data: nothing here feeds a score."""

    __tablename__ = "company_decks"
    __table_args__ = (UniqueConstraint("stock_id", "quarter", name="company_decks_stock_quarter_uniq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    quarter: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, index=True)  # READ NO_TEXT NO_KPIS NO_FILING FAILED
    kind: Mapped[str | None] = mapped_column(String, nullable=True)          # DECK or PRESS_RELEASE
    filed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    url: Mapped[str | None] = mapped_column(String, nullable=True)
    pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pages_read: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kept: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CompanyKpi(Base):
    """One number the company published. `value` was found on page `page` of the filing."""

    __tablename__ = "company_kpis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deck_id: Mapped[int] = mapped_column(Integer, ForeignKey("company_decks.id", ondelete="CASCADE"), nullable=False, index=True)
    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    section: Mapped[str] = mapped_column(String, nullable=False)
    segment: Mapped[str] = mapped_column(String, nullable=False)
    metric: Mapped[str] = mapped_column(String, nullable=False)
    unit: Mapped[str | None] = mapped_column(String, nullable=True)
    period: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[float] = mapped_column(Numeric(22, 4), nullable=False)
    page: Mapped[int] = mapped_column(Integer, nullable=False)


class CompanyPlan(Base):
    """A future plan the company stated. `quote` was found word for word on page `page`."""

    __tablename__ = "company_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deck_id: Mapped[int] = mapped_column(Integer, ForeignKey("company_decks.id", ondelete="CASCADE"), nullable=False, index=True)
    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    page: Mapped[int] = mapped_column(Integer, nullable=False)


# ── Trendline Pressure (app/technical/trendlines/) ─────────────────────────────────────

class TrendlineScore(Base):
    """A stock's best falling resistance line on one timeframe, and the setup around it.
    Its own screen: nothing here feeds another score. `detail` holds the line, its touches
    and the reasons."""

    __tablename__ = "trendline_scores"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    timeframe: Mapped[str] = mapped_column(String, primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, index=True)
    pressure: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True, index=True)
    quality: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)
    touches: Mapped[int] = mapped_column(Integer, nullable=False)
    close: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    resistance: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    distance_pct: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    proximity: Mapped[str] = mapped_column(String, nullable=False)
    support: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    prior_advance_pct: Mapped[float | None] = mapped_column(Numeric(10, 1), nullable=True)
    volume_ratio: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    dry_up: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    dried_up: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    accumulation: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    accumulating: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    improving: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    contraction: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    tightening: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rsi: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    rs: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    stage: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    sub_stage: Mapped[str | None] = mapped_column(String, nullable=True)
    newly_near: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    nifty_500: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    vcp: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TrendlineSetting(Base):
    """An override of one default in app/technical/trendlines/settings.py."""

    __tablename__ = "trendline_settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[float] = mapped_column(Numeric(10, 3), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TrendlineLine(Base):
    """A line in a stock's sequence, as it stands after the latest scan: active, a candidate, or
    history. `number` is the Trendline 1, 2, 3 on the chart; a re-drawn line keeps its number,
    and `lead` marks the line that number stands for."""

    __tablename__ = "trendline_lines"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    timeframe: Mapped[str] = mapped_column(String, primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    lead: Mapped[bool] = mapped_column(Boolean, nullable=False)
    state: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str | None] = mapped_column(String, nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_price: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    second_date: Mapped[date] = mapped_column(Date, nullable=False)
    second_price: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    slope: Mapped[float] = mapped_column(Float, nullable=False)
    touches: Mapped[list] = mapped_column(JSON, nullable=False)
    created_on: Mapped[date] = mapped_column(Date, nullable=False)
    activated_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    ended_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resistance: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    distance_pct: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    quality: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)
    confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    pokes: Mapped[int] = mapped_column(Integer, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TrendlineManual(Base):
    """A line the user drew on a stock's chart. Shown beside the detected line; it never
    changes the stock's status or score."""

    __tablename__ = "trendline_manual"

    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True)
    timeframe: Mapped[str] = mapped_column(String, primary_key=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_price: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_price: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TrendlineSignal(Base):
    """One past setup, as it looked on the day, and what happened next. Replaced whole by each
    backtest. `reached` is False while too few bars have passed to judge the full period."""

    __tablename__ = "trendline_signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stock_id: Mapped[str] = mapped_column(String, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    timeframe: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    detected_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    close: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    resistance: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    distance_pct: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    quality: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)
    pressure: Mapped[float | None] = mapped_column(Numeric(5, 1), nullable=True)
    touches: Mapped[int] = mapped_column(Integer, nullable=False)
    dried_up: Mapped[bool] = mapped_column(Boolean, nullable=False)
    accumulating: Mapped[bool] = mapped_column(Boolean, nullable=False)
    tightening: Mapped[bool] = mapped_column(Boolean, nullable=False)
    vcp: Mapped[bool] = mapped_column(Boolean, nullable=False)
    market: Mapped[str] = mapped_column(String, nullable=False)   # RISING or FALLING: Nifty 500 against its 200-day average
    nifty_500: Mapped[bool] = mapped_column(Boolean, nullable=False)
    broke_out: Mapped[bool] = mapped_column(Boolean, nullable=False)
    bars_to_break: Mapped[int | None] = mapped_column(Integer, nullable=True)
    failed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    best_pct: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)    # maximum favourable excursion
    worst_pct: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)   # maximum adverse excursion
    return_pct: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    excess_pct: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    reached: Mapped[bool] = mapped_column(Boolean, nullable=False)


class TrendlineBaseline(Base):
    """How an ordinary stock did over the same period: what a setup has to beat."""

    __tablename__ = "trendline_baseline"

    market: Mapped[str] = mapped_column(String, primary_key=True)
    nifty_500: Mapped[bool] = mapped_column(Boolean, primary_key=True)
    readings: Mapped[int] = mapped_column(Integer, nullable=False)
    mean_excess: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    median_excess: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    beat_share: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)


# ── Market structure and breadth (app/markets/structure/) ───────────────────────────────

class MarketIndex(Base):
    """An index on the market structure page. Switching one off leaves it out of every reading."""

    __tablename__ = "market_universe"

    index_name: Mapped[str] = mapped_column(String, primary_key=True)
    label: Mapped[str] = mapped_column(String, nullable=False)
    group_name: Mapped[str] = mapped_column(String, nullable=False)
    members_id: Mapped[str | None] = mapped_column(String, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort: Mapped[int] = mapped_column(Integer, nullable=False)


class MarketReading(Base):
    """An index against a benchmark on one date and timeframe, kept for every date so rotation
    trails and transitions read directly from here. Rebuilt whole by `app.markets.structure.runner`."""

    __tablename__ = "market_index_daily"

    index_name: Mapped[str] = mapped_column(String, primary_key=True)
    benchmark: Mapped[str] = mapped_column(String, primary_key=True)
    timeframe: Mapped[str] = mapped_column(String, primary_key=True)
    bar_date: Mapped[date] = mapped_column(Date, primary_key=True)
    close: Mapped[float | None] = mapped_column(Numeric(16, 2), nullable=True)
    rs_ratio: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    rs_momentum: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    quadrant: Mapped[str] = mapped_column(String, nullable=False)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rel_1m: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    rel_3m: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    rel_6m: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    rel_12m: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    abs_1m: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    abs_3m: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    price_state: Mapped[str | None] = mapped_column(String, nullable=True)
    opportunity: Mapped[str] = mapped_column(String, nullable=False)
    weakening: Mapped[str | None] = mapped_column(String, nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MarketBreadth(Base):
    """How many stocks in a universe took part on a day. `universe` is `all` or an index's id."""

    __tablename__ = "market_breadth_daily"

    universe: Mapped[str] = mapped_column(String, primary_key=True)
    bar_date: Mapped[date] = mapped_column(Date, primary_key=True)
    stocks: Mapped[int] = mapped_column(Integer, nullable=False)
    advances: Mapped[int] = mapped_column(Integer, nullable=False)
    declines: Mapped[int] = mapped_column(Integer, nullable=False)
    unchanged: Mapped[int] = mapped_column(Integer, nullable=False)
    above_20: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    above_50: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    above_150: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    above_200: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    new_highs: Mapped[int] = mapped_column(Integer, nullable=False)
    new_lows: Mapped[int] = mapped_column(Integer, nullable=False)
    bullish: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    bearish: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MarketRegime(Base):
    """The market's condition on a day, with the facts that decided it."""

    __tablename__ = "market_regime_daily"

    bar_date: Mapped[date] = mapped_column(Date, primary_key=True)
    condition: Mapped[str] = mapped_column(String, nullable=False)
    reasons: Mapped[list] = mapped_column(JSON, nullable=False)


class MarketSetting(Base):
    """A page override of a default in app/markets/structure/settings.py."""

    __tablename__ = "market_settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)



class AuthUser(Base):
    """An account. Everyone signs in; nobody uses the app until an admin approves them (app/auth)."""

    __tablename__ = "auth_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)   # always lower case
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String, nullable=True)   # argon2; None for Google-only accounts
    google_sub: Mapped[str | None] = mapped_column(String, nullable=True, unique=True)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    role: Mapped[str] = mapped_column(String, nullable=False, default="member")   # admin | member
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")   # pending | active | disabled | rejected
    can_use_ai: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)   # full analyses, deep reports, assistant, voice
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    signup_method: Mapped[str] = mapped_column(String, nullable=False)   # google | password | admin
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthSession(Base):
    """A signed-in browser. Only a hash of the cookie is stored, so a database copy cannot sign anyone in."""

    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ip: Mapped[str | None] = mapped_column(String, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String, nullable=True)


class AuthEvent(Base):
    """Audit log: sign-ins, failed attempts, sign-ups and every admin action."""

    __tablename__ = "auth_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    event: Mapped[str] = mapped_column(String, nullable=False)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)   # whom it is about
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True)   # who did it, for admin actions
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    ip: Mapped[str | None] = mapped_column(String, nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class AuthSetting(Base):
    """App-wide settings: the access switches (lockdown, the kill switch, and whether sign-ups are
    open), and the app's registration with INDmoney's MCP server (client secret sealed)."""

    __tablename__ = "auth_settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_by: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AuthUsage(Base):
    """Time a person actively used the app: seconds per day, hour (IST) and page.
    Counted by the browser only while the tab is visible and the person has moved,
    typed or scrolled in the last two minutes, so an open but idle tab adds nothing."""

    __tablename__ = "auth_usage"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    hour: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    section: Mapped[str] = mapped_column(String, primary_key=True)
    seconds: Mapped[int] = mapped_column(Integer, nullable=False)


class VerificationResult(Base):
    """One deterministic check on a company's data (app/fundamental/validation/, plan Phase 2). Recorded in shadow mode:
    nothing acts on these yet. A run's rows share run_id."""

    __tablename__ = "fa_verification_results"
    __table_args__ = (Index("ix_fa_verification_company_created", "company_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    company_id: Mapped[str] = mapped_column(String, nullable=False)
    analysis_id: Mapped[str | None] = mapped_column(String, nullable=True)
    check_name: Mapped[str] = mapped_column(String, nullable=False)          # "check" is a reserved SQL word
    status: Mapped[str] = mapped_column(String, nullable=False, index=True)   # PASS WARNING REJECT REQUIRES_RETRY REQUIRES_RETRIEVAL
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    statement_type: Mapped[str | None] = mapped_column(String, nullable=True)
    period: Mapped[str | None] = mapped_column(String, nullable=True)
    difference: Mapped[float | None] = mapped_column(Float, nullable=True)
    denominator: Mapped[float | None] = mapped_column(Float, nullable=True)
    ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    tolerance: Mapped[float | None] = mapped_column(Float, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    mode: Mapped[str] = mapped_column(String, nullable=False)                 # record | enforce
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartIndicatorTemplate(Base):
    """A named set of chart indicators one user saved (Technical Screener → Chart). User content only: no market
    values are stored for the chart (docs/specs/tradingview/)."""

    __tablename__ = "chart_indicator_templates"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_chart_indicator_templates_user_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    specs: Mapped[list] = mapped_column(JSON, nullable=False)          # [{"id", "params", "style"}]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartLayout(Base):
    """A named chart layout one user saved (Technical Screener → Chart, roadmap Phase 10): the grid (1, 2 or 4 charts),
    what is synced, and each chart's symbol, timeframe, chart type, indicators and comparison. User content only."""

    __tablename__ = "chart_layouts"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_chart_layouts_user_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    layout: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartScript(Base):
    """A formula one user wrote for the chart ("My scripts", W6): the text only; values are computed when drawn."""

    __tablename__ = "chart_scripts"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_chart_scripts_user_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    pane: Mapped[str] = mapped_column(String, nullable=False, default="own")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartAlert(Base):
    """An alert one user set on a chart (W7): a condition on price, an indicator line or a drawing, how often it may
    fire, when it expires and how to notify. Checked every minute while the live feed runs."""

    __tablename__ = "chart_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    stock_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    tf: Mapped[str] = mapped_column(String, nullable=False)
    condition: Mapped[dict] = mapped_column(JSON, nullable=False)
    frequency: Mapped[str] = mapped_column(String, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    notify: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")
    last_fired_bar: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartAlertEvent(Base):
    """One time an alert fired, and how it was delivered (in the app, sound, email)."""

    __tablename__ = "chart_alert_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[int] = mapped_column(Integer, ForeignKey("chart_alerts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    fired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    bar_t: Mapped[int] = mapped_column(BigInteger, nullable=False)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    delivery: Mapped[dict] = mapped_column(JSON, nullable=False)
    seen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ChartWatchlist(Base):
    """A named list of symbols one user keeps beside the chart (W9): [{symbol, flag}] in their order."""

    __tablename__ = "chart_watchlists"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_chart_watchlists_user_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    items: Mapped[list] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartNote(Base):
    """A private note or idea one user keeps on a stock ("Community", W12). Never shared or published."""

    __tablename__ = "chart_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True)
    stock_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False, default="note")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartUserSettings(Base):
    """One user's chart settings (W1): colours, status line, scales, canvas, events, shortcuts. User content only."""

    __tablename__ = "chart_user_settings"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True)
    settings: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChartDrawing(Base):
    """One drawing a user made on a stock's chart (trendline, channel, Fibonacci, text, measure …). Points are candle
    time and price, never pixels, so a drawing shows on any timeframe whose range holds it. User content only."""

    __tablename__ = "chart_drawings"

    id: Mapped[str] = mapped_column(String, primary_key=True)                    # client-made uuid
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False)
    stock_id: Mapped[str] = mapped_column(String, nullable=False)
    tf_scope: Mapped[str] = mapped_column(String, nullable=False, default="all")  # "all" or one timeframe
    kind: Mapped[str] = mapped_column(String, nullable=False)
    points: Mapped[list] = mapped_column(JSON, nullable=False)                    # [{"t": epoch, "p": price}]
    style: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    text: Mapped[str | None] = mapped_column(String, nullable=True)
    locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_chart_drawings_user_stock", "user_id", "stock_id"),)
