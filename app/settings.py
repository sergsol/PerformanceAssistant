"""Application settings, loaded from environment / .env.

The DB URL is swappable: SQLite locally + in tests, Postgres in production
(Render). Because we use SQLModel/SQLAlchemy, only this string changes.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Core ---
    app_name: str = "Performance Assistant"
    secret_key: str = "dev-only-change-me"  # signs session tokens; MUST be overridden in prod
    debug: bool = False
    # Signed-in tier (accounts, paid history). Off by default: the public app stores nothing.
    enable_accounts: bool = False
    app_env: str = "production"  # "test" enables the in-memory mail outbox endpoint (tests only)
    # Comma-separated browser origins allowed to call the API ('*' = any).
    cors_origins: str = "*"

    # --- Sign-in (only used when enable_accounts) ---
    google_client_id: str = ""  # public OAuth client id; not a secret
    frontend_url: str = "https://performcompass.com"  # where magic links point
    mail_provider: str = "stub"  # "stub" | "scaleway"
    mail_from: str = "hello@performcompass.com"
    mail_api_key: str = ""  # Scaleway IAM secret key; set only in the Render dashboard
    mail_project_id: str = ""  # Scaleway project id
    magic_link_ttl_minutes: int = 15
    magic_link_limit_per_hour: int = 5

    # --- Goal reminders (opt-in mail for paid users; needs enable_accounts) ---
    enable_reminders: bool = False
    api_public_url: str = "https://api.performcompass.com"  # base of one-click unsubscribe links
    reminders_token: str = ""  # bearer token for POST /api/internal/reminders/run; empty = off

    # --- Billing (Paddle, Merchant of Record; needs enable_accounts). Off by default. ---
    # Secrets (API key, webhook secret) are set only in the Render dashboard, never in git.
    enable_billing: bool = False
    paddle_env: str = "sandbox"  # "sandbox" | "production"
    paddle_api_key: str = ""  # server-side key; creates customer portal sessions
    paddle_webhook_secret: str = ""  # notification destination secret key
    paddle_client_token: str = ""  # public client-side token for Paddle.js
    paddle_price_monthly: str = ""  # pri_... ids from the Paddle dashboard
    paddle_price_yearly: str = ""
    paddle_price_pass: str = ""  # one-time 3-month pass
    billing_grace_days: int = 7  # access kept after a failed renewal
    billing_pass_days: int = 92  # length of the 3-month pass
    webhook_tolerance_seconds: int = 300  # reject signatures older than this

    # --- Auth lifetimes ---
    access_token_ttl_minutes: int = 15  # short-lived access token (JWT)
    refresh_token_ttl_days: int = 30  # longer-lived refresh token (server-side, revocable)
    # A just-rotated token still works this long, so two tabs or a quick reload that race on
    # the same cookie do not sign the user out. Later reuse revokes the whole family.
    refresh_reuse_grace_seconds: int = 10

    # --- Database ---
    # Local/dev/test default is SQLite. In production set DATABASE_URL to the
    # Render Postgres connection string (postgresql+psycopg://...).
    database_url: str = "sqlite:///./perfreviewbot.db"

    # --- LLM ---
    llm_provider: str = "gemini"  # "gemini" | "openai" | "groq" | "stub"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.6-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    # --- Anonymous /api/assess guard rails (the endpoint calls a paid LLM) ---
    assess_rate_limit_per_hour: int = 20  # per client IP; 0 disables the limit
    assess_max_self_report_chars: int = 8000
    # Hard floor: below this the model has nothing to grade, so we refuse before the LLM call.
    assess_min_self_report_chars: int = 400
    # Global cap across ALL clients per UTC day (budget guard); 0 disables.
    assess_daily_cap: int = 300
    # Render adds the real client IP as the LAST X-Forwarded-For entry.
    trusted_proxy_hops: int = 1

    # --- Observability (all optional; see docs/OBSERVABILITY.md) ---
    app_version: str = "dev"
    sentry_dsn: str = ""  # empty = Sentry disabled
    # Bearer token for GET /api/metrics. Empty = endpoint disabled (404).
    metrics_token: str = ""

    # Assessment reproducibility knob for calibration tests
    llm_temperature: float = 0.2


@lru_cache
def get_settings() -> Settings:
    return Settings()
