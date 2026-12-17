from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.auth.mail import build_mailer
from app.billing.provider import build_provider
from app.observability import (
    PROCESS_STARTED,
    init_sentry,
    install_request_logging,
    log_event,
    setup_logging,
)
from app.routes import (
    api,
    api_achievements,
    api_auth,
    api_billing,
    api_company,
    api_growth,
    api_history,
    api_reminders,
)
from app.services.ratelimit import DailyCap, RateLimiter
from app.settings import get_settings

# In production the React frontend is deployed separately (see render.yaml).
# When a local build exists (e.g. built by CI before the UI/Playwright job, or
# during local dev), serve it directly so the API and frontend can run as a
# single process without needing a second dev server.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


setup_logging()
SENTRY_ON = init_sentry()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log_event(
        logging.getLogger("app"),
        "boot",
        boot_seconds=round(time.time() - PROCESS_STARTED, 2),
        provider=get_settings().llm_provider,
        sentry=SENTRY_ON,
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    # No public API docs: the app is a single-purpose tool. The machine-readable schema is served
    # only in the test environment, where the contract tests read it.
    app = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.app_env == "test" else None,
    )
    app.state.assess_limiter = RateLimiter(settings.assess_rate_limit_per_hour)
    app.state.daily_cap = DailyCap(settings.assess_daily_cap)
    app.state.mailer = build_mailer(settings)
    app.state.billing = build_provider(settings)
    app.state.magic_limiter = RateLimiter(settings.magic_link_limit_per_hour)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]
    if settings.enable_accounts and "*" in origins:
        raise RuntimeError("CORS_ORIGINS must list exact origins when ENABLE_ACCOUNTS is true")
    if settings.enable_accounts and settings.app_env != "test":
        # Fail loudly rather than launch with sign-in links that never arrive or a guessable key.
        if settings.mail_provider == "stub" or not settings.mail_api_key:
            raise RuntimeError(
                "Set MAIL_PROVIDER=scaleway and MAIL_API_KEY when ENABLE_ACCOUNTS is true"
            )
        if settings.secret_key == "dev-only-change-me" or len(settings.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be set to a random value of 32+ characters")
    if (
        settings.enable_reminders
        and settings.enable_accounts
        and settings.app_env != "test"
        and not settings.reminders_token
    ):
        raise RuntimeError("Set REMINDERS_TOKEN when ENABLE_REMINDERS is true")
    # Billing only exists on top of accounts; with accounts off its routes are never mounted.
    if settings.enable_billing and settings.enable_accounts and settings.app_env != "test":
        missing = [
            name
            for name, value in (
                ("PADDLE_API_KEY", settings.paddle_api_key),
                ("PADDLE_WEBHOOK_SECRET", settings.paddle_webhook_secret),
                ("PADDLE_CLIENT_TOKEN", settings.paddle_client_token),
            )
            if not value
        ]
        if missing:
            raise RuntimeError("Set " + ", ".join(missing) + " when ENABLE_BILLING is true")
    # Cookies (the refresh token) are used only when accounts are enabled.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=settings.enable_accounts,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    install_request_logging(app)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    if settings.enable_accounts:
        app.include_router(api_auth.router)
        app.include_router(api_history.router)
        app.include_router(api_company.router)
        app.include_router(api_achievements.router)
        app.include_router(api_growth.router)
        if settings.enable_reminders:
            app.include_router(api_reminders.router)
            if settings.app_env == "test":
                app.include_router(api_reminders.test_router)
        if settings.enable_billing:
            app.include_router(api_billing.router)
        if settings.app_env == "test":
            app.include_router(api_auth.test_router)
    app.include_router(api.router)

    if FRONTEND_DIST.is_dir():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str) -> FileResponse:
            """Serve the built SPA, falling back to index.html for client-side routes."""
            candidate = FRONTEND_DIST / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app


app = create_app()
