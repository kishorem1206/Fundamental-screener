from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import config
from app.logger import logger
from app.routes.platform import admin, auth, health, jobs, stocks, sources, voice
from app.routes.analysis import fundamental, banking_data, governance, valuation, analyst_consensus, documents, company_summary, yfinance_extended, segments, broker_reports, brands, concall, premium, history_charts, pl_intelligence, balance_sheet_intelligence, cash_flow_intelligence, quarterly_intelligence, bank_roe, bie, company_kpis
from app.routes.screens import screening, sectors, company_scores, quick_scores, framework, canslim, ratio_context
from app.routes.markets import market_movers, ipo_issues, prices, nse, macro, market, daily
from app.routes.portfolio import portfolio, portfolio_analytics
from app.routes.technical import stages, trendlines
from app.routes import insights
from app.auth.middleware import AuthMiddleware
from app.fno.mount import fno_app, updates as fno_updates
from app.mcp.server import mcp_asgi_app, mcp_server
from app.infrastructure.database.client import close_database
from app.infrastructure.redis.client import close_redis
from app.infrastructure.redis.technical_client import close_redis as close_technical_redis
from app.infrastructure.middleware.correlation import CorrelationMiddleware
from app.routes.technical.router import register_agents as register_technical_agents, router as technical_router
from app.technical.shared.errors import AppError


def _kite_keys_from_env() -> None:
    """The backend starts without them too: every page then says that Kite is not connected."""
    from app.infrastructure.database.client import get_db
    from app.portfolio import connections

    db = get_db()
    try:
        logger.info("Kite keys", from_env=connections.use_env_keys(db))
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("The Kite keys in backend/.env were not taken over", error=type(exc).__name__)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    register_technical_agents()
    from app.routes.analysis.fundamental import fail_interrupted

    interrupted = fail_interrupted()
    logger.info("Kishore Stock Screener API started", port=config.api_port, env=config.node_env, interrupted_analyses=interrupted)
    _kite_keys_from_env()
    from app.prices.live import feed

    if config.live_prices:
        feed.start()
    if config.fno_updates:
        fno_updates.start()
    # The MCP session manager runs its own task group for the life of the
    # process — app.mount() does NOT auto-start a mounted sub-app's lifespan,
    # so without this every MCP request fails with "Task group is not
    # initialized" (confirmed the hard way while building Stage 1).
    async with mcp_server.session_manager.run():
        yield
    logger.info("Shutting down")
    feed.stop()
    fno_updates.stop()
    close_database()
    close_redis()
    close_technical_redis()


app = FastAPI(
    title="Kishore Stock Screener API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Innermost of the three: every /api, /mcp and docs request must come from a signed-in,
# approved account (app/auth/policy.py says which need an admin or AI access).
app.add_middleware(AuthMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Sets request.state.correlation_id, which the technical screener's errors report.
app.add_middleware(CorrelationMiddleware)


@app.exception_handler(AppError)
async def technical_error_handler(request: Request, exc: AppError) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    logger.warning("App error", error_code=exc.code, message=exc.message, path=str(request.url))
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "message": exc.message, "correlation_id": correlation_id},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error", error=str(exc), path=str(request.url))
    return JSONResponse(
        status_code=500,
        content={"error": "INTERNAL_ERROR", "message": "An unexpected error occurred"},
    )


app.include_router(health.router)
app.include_router(daily.router)
app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(admin.router)
app.include_router(stocks.router)
app.include_router(fundamental.router)
app.include_router(banking_data.router)
app.include_router(screening.router)
app.include_router(governance.router)
app.include_router(valuation.router)
app.include_router(sectors.router)
app.include_router(ratio_context.router)
app.include_router(sources.router)
app.include_router(analyst_consensus.router)
app.include_router(documents.router)
app.include_router(company_summary.router)
app.include_router(yfinance_extended.router)
app.include_router(segments.router)
app.include_router(market_movers.router)
app.include_router(broker_reports.router)
app.include_router(brands.router)
app.include_router(concall.router)
app.include_router(premium.router)
app.include_router(history_charts.router)
app.include_router(pl_intelligence.router)
app.include_router(balance_sheet_intelligence.router)
app.include_router(cash_flow_intelligence.router)
app.include_router(quarterly_intelligence.router)
app.include_router(bank_roe.router)
app.include_router(company_scores.router)
app.include_router(quick_scores.router)
app.include_router(ipo_issues.router)
app.include_router(bie.router)
app.include_router(prices.router)
app.include_router(framework.router)
app.include_router(portfolio.router)
app.include_router(portfolio_analytics.router)
app.include_router(nse.router)
app.include_router(macro.router)
app.include_router(canslim.router)
app.include_router(stages.router)
app.include_router(company_kpis.router)
app.include_router(trendlines.router)
app.include_router(voice.router)
app.include_router(market.router)
app.include_router(technical_router)
app.include_router(insights.router)

# The F&O pages (app/fno), an app of their own behind the same sign-in
app.mount("/api/fno", fno_app())

# Architecture v2 Stage 1: MCP interface layer, mounted here rather than run
# as a separate process — see app/mcp/server.py's module docstring.
app.mount("/mcp", mcp_asgi_app())
