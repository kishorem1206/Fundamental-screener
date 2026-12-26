from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    node_env: str = "development"
    api_port: int = 3002
    api_host: str = "0.0.0.0"

    database_url: str = "postgresql://screener:screener@localhost:5433/screener"
    database_pool_min: int = 2
    database_pool_max: int = 10

    redis_url: str = "redis://localhost:6379"
    redis_key_prefix: str = "fa:"

    # Encrypts each person's broker keys and sessions in the database (app/auth/vault.py).
    # A Fernet key; losing it means everyone re-enters their broker keys. Never sent to the browser.
    app_encryption_key: str = ""
    live_prices: bool = True   # today's candle every minute while NSE is open (app/prices/live.py)
    fno_updates: bool = True   # the exchanges' files for the F&O pages, every half hour while the backend runs (app/fno/mount.py)

    # The owner's Kite Connect app (developers.kite.trade), read when the backend starts and used by the whole app: Portfolio,
    # F&O and live prices (app/portfolio/connections.py::use_env_keys). Blank: the pair saved in Broker settings. Zerodha
    # still asks for a login every day.
    kite_api_key: str = ""
    kite_api_secret: str = ""

    # Chart alert emails (W7, user 2026-12-07): a Gmail account with an app password, added to backend/.env by the
    # user. Sent to smtp_to, or to smtp_user when blank. Blank = alerts are shown in the app only.
    smtp_user: str = ""
    smtp_app_password: str = ""
    smtp_to: str = ""

    # Accounts (app/auth). Everyone signs in; new accounts wait for an admin.
    # public_url is the address people open (the Vite port locally, or the
    # https name the app is served under); Google and Kite redirect back to it.
    public_url: str = "http://localhost:5174"
    session_days: int = 30
    google_client_id: str = ""
    google_client_secret: str = ""
    # Google sign-ins with these addresses become admins on their first sign-in
    # (Google has verified the address; password sign-ups never get this).
    admin_emails: str = ""
    # Bearer token for scripts and MCP clients; acts as the first admin. Blank = off.
    api_token: str = ""

    llm_provider: str = "gpt-oss"  # read by app/llm/providers/factory.py
    llm_model: str = "openai/gpt-oss-20b"
    llm_api_key: str = ""
    llm_api_base_url: str = "https://api.groq.com/openai/v1"
    llm_max_tokens: int = 4096
    llm_temperature: float = 0.1
    voice_model: str = "whisper-large-v3"   # the assistant's microphone, on the same Groq key
    assistant_fallback_model: str = "openai/gpt-oss-120b"   # rate limits are per model, so this one is usually still free

    # The report's layout: "current", or "previous" for the one before 26 Dec 2026 (kept as a packed template). The words and figures are
    # the same data; only how it is laid out differs. Read by app/reporting/html_export_service.py.
    report_layout: str = "current"

    # Local Ollama fallback — used only when the primary (Groq) call hits a
    # rate limit (429), not for other failure modes (a malformed prompt
    # should surface as a real error, not silently degrade to a weaker
    # model). See app/llm/client.py's module docstring.
    # Claude (Anthropic API), used through app/llm/client.py::ask (Phase 1 of the Claude migration).
    # llm_primary is the rollback switch: "groq" sends every ask() to Groq gpt-oss (today's behaviour);
    # "claude" sends fast work to Haiku and reasoning to Opus, with Groq as the fallback.
    # The key is read from backend/.env and passed to the SDK explicitly; never export it in a shell
    # (the Claude Code CLI would then bill the API instead of the user's subscription).
    llm_primary: str = "groq"
    # Deterministic validation (app/fundamental/validation/, plan Phase 2): "record" stores every check's result and acts on
    # none; "off" skips it. Off until the user approves migration 0076 on the production database (the bench sets
    # VALIDATION_MODE=record in scripts/bench_env.sh). "enforce" is a later step that needs the user's approval.
    validation_mode: str = "off"
    # Opus advisory verifier (app/fundamental/validation/advisor.py, plan Phase 6): "on" sends an analysis's non-PASS findings
    # to Opus once for a likely cause and a suggested action. Advice only: it never changes a status or a value.
    # Off by default because each analysis it runs on is a billed Opus call; turning it on needs the user's approval.
    validation_advisor: str = "off"
    # Full-analysis runner (app/orchestration/, plan Phase 4): "sequential" runs the task list in its declared
    # order; "dag" schedules it over its dependency graph (first ready task in declared order, so with one
    # worker the order is identical). More than one worker is Phase 5 and needs the user's approval.
    pipeline_runner: str = "sequential"
    pipeline_max_workers: int = 1
    # Nightly/weekly chains (app/jobs/, plan Phase 8): "script" runs scripts/scheduled/daily.sh and weekly.sh as they
    # always ran; "chain" runs the same steps through app/jobs/nightly.py under a cross-process lock that the
    # backend's live catch-up and recalculation also take. Switching to "chain", and more than one worker, each
    # need the user's approval.
    nightly_runner: str = "script"
    nightly_max_workers: int = 1
    anthropic_api_key: str = ""
    llm_fast_model: str = "claude-haiku-5-5"
    llm_reasoning_model: str = "claude-opus-5-5"
    llm_fallback_enabled: bool = True
    llm_fallback_base_url: str = "http://localhost:11434/v1"
    llm_fallback_model: str = "llama3.2:3b"

    # Concall Intelligence System, Stage C2 — Ollama's native (non-OpenAI-
    # compat) API for embeddings. The doc calls for "EmbeddingGemma"
    # specifically; `qwen3-embedding` is what's actually pulled locally
    # (confirmed via `ollama list`), used instead rather than pulling a new
    # model. See app/fundamental/interpretation/embeddings.py's module docstring.
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "qwen3-embedding"
    embedding_dims: int = 4096

    log_level: str = "INFO"
    log_pretty: bool = True

    minio_endpoint: str = "localhost:9092"
    minio_access_key: str = "screener"
    minio_secret_key: str = "screener123"
    minio_bucket: str = "fa-documents"
    minio_secure: bool = False
    # Benchmark runs (scripts/bench_env.sh) set this so no document is written to the shared bucket;
    # put_document then skips the write and returns the digest as if stored. Never set in normal use.
    storage_read_only: bool = False
    # Key prefix of the technical screener's own Redis cache (app/infrastructure/redis/technical_client.py).
    # Only benchmark runs change it, so they never read or overwrite the real cache.
    technical_redis_key_prefix: str = "screener:"

    cors_origins: str = "http://localhost:5174,http://localhost:3000"
    reports_dir: str = "./reports"

    # Screener.in login (optional) — anonymous scraping only ever returns the
    # free "Key Points" preview (its first section); the remaining sections
    # live behind a login-gated wiki page. When these are set,
    # screener_client.py logs in via Playwright first and fetches the full
    # commentary page instead of the truncated preview. Left blank, ingestion
    # silently falls back to the anonymous preview — never raises.
    screener_email: str = ""
    screener_password: str = ""

    # IndianAPI.in (stock.indianapi.in) — Free plan. Only used for analyst
    # rating distribution and market-wide movers, not covered elsewhere.
    indianapi_key: str = ""

    # Gemini (Google AI) — 2026-09-15 evaluation: user wants to compare
    # against the Groq gpt-oss-20b primary (`app/llm/client.py::llm_client`)
    # for extraction-style calls. Accessed via Google's OpenAI-compatible
    # endpoint so it's a drop-in LLMClient config, not a new SDK dependency.
    gemini_api_key: str = ""
    gemini_api_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_model: str = "gemini-3.8-flash"
    company_kpi_model: str = "gemini-3.5-flash-lite"   # app/fundamental/company_kpis/: reads each filing's PDF, charts included
    # Who reads the company-KPI filings. "gemini" (default): the free Gemini reader, whatever LLM_PRIMARY says (user,
    # 2026-12-06, after the first nightly Opus run spent the $20 balance on 35 of 1,780 due filings). "claude": Opus reads
    # them, only while LLM_PRIMARY=claude too; billed per filing (about $0.25-1.20), so set it only with the user's approval.
    company_kpi_reader: str = "gemini"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


config = Settings()
