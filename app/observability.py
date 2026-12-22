"""Privacy-safe observability: JSON logs, in-memory metrics, optional Sentry.

Privacy contract (the site promises it stores no user data):
  * Only metadata is ever logged or counted: route template, method, status,
    duration, request id, provider/model, token counts. Never request/response
    bodies, query strings, client IPs, headers or the user's assessment text.
  * Metrics live in process memory only and reset on restart/cold start.
  * Sentry is off unless SENTRY_DSN is set, and is configured without PII.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import defaultdict

from app.settings import get_settings

PROCESS_STARTED = time.time()

# Approximate USD per 1M tokens (input, output). Estimates only: provider
# pricing changes, so treat the cost figure as a budget signal, not an invoice.
_PRICES_PER_M: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gemini-2.5-flash": (0.30, 2.50),
    # Google list price is $0.75/$3.75 through 2026-12-31 and $1.50/$7.50 from 2027-01-01;
    # the higher, lasting rate keeps the estimate on the safe side.
    "gemini-3.6-flash": (1.50, 7.50),
}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info and record.exc_info[0] is not None:
            # Exception type only: messages can echo user input or provider bodies.
            payload["exc_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False)


def log_event(logger: logging.Logger, msg: str, level: int = logging.INFO, **fields) -> None:
    logger.log(level, msg, extra={"fields": fields})


def setup_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    # Uvicorn's access log includes client IPs and full URLs: replaced by our own.
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("httpx").setLevel(logging.WARNING)  # URLs can carry API keys


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    price = _PRICES_PER_M.get(model)
    if price is None:
        return None
    return (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000


class Metrics:
    """Thread-safe in-memory counters. Aggregates only, never per-user data."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests: dict[str, int] = defaultdict(int)  # "METHOD route status"
        self.latency_ms: dict[str, list[float]] = defaultdict(list)  # per route, bounded
        self.llm_calls: dict[str, int] = defaultdict(int)  # "provider:model:outcome"
        self.llm_tokens_in = 0
        self.llm_tokens_out = 0
        self.llm_cost_usd = 0.0
        self.llm_latency_ms: list[float] = []
        self.first_request_after_boot_ms: float | None = None
        self._first_seen = False

    def record_request(self, method: str, route: str, status: int, ms: float) -> None:
        with self._lock:
            self.requests[f"{method} {route} {status}"] += 1
            lat = self.latency_ms[route]
            lat.append(ms)
            del lat[:-500]
            if not self._first_seen:
                self._first_seen = True
                self.first_request_after_boot_ms = ms

    def record_llm(
        self,
        provider: str,
        model: str,
        outcome: str,
        ms: float,
        tokens_in: int = 0,
        tokens_out: int = 0,
    ) -> None:
        cost = estimate_cost_usd(model, tokens_in, tokens_out)
        with self._lock:
            self.llm_calls[f"{provider}:{model}:{outcome}"] += 1
            self.llm_tokens_in += tokens_in
            self.llm_tokens_out += tokens_out
            if cost:
                self.llm_cost_usd += cost
            self.llm_latency_ms.append(ms)
            del self.llm_latency_ms[:-500]

    @staticmethod
    def _pct(values: list[float], p: float) -> float | None:
        if not values:
            return None
        s = sorted(values)
        return round(s[min(len(s) - 1, int(len(s) * p))], 1)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "uptime_seconds": round(time.time() - PROCESS_STARTED),
                "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(PROCESS_STARTED)),
                "first_request_ms": self.first_request_after_boot_ms,
                "requests": dict(self.requests),
                "latency_ms": {
                    r: {"p50": self._pct(v, 0.5), "p95": self._pct(v, 0.95), "n": len(v)}
                    for r, v in self.latency_ms.items()
                },
                "llm": {
                    "calls": dict(self.llm_calls),
                    "tokens_in": self.llm_tokens_in,
                    "tokens_out": self.llm_tokens_out,
                    "est_cost_usd": round(self.llm_cost_usd, 4),
                    "latency_ms": {
                        "p50": self._pct(self.llm_latency_ms, 0.5),
                        "p95": self._pct(self.llm_latency_ms, 0.95),
                    },
                },
            }


metrics = Metrics()
_req_logger = logging.getLogger("request")


def _route_template(request) -> str:
    route = request.scope.get("route")
    # Template (e.g. /api/x/{id}), never the raw path/query: unmatched paths are bucketed.
    return getattr(route, "path", None) or "unmatched"


def install_request_logging(app) -> None:
    @app.middleware("http")
    async def request_logging(request, call_next):
        rid = uuid.uuid4().hex[:12]
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            ms = (time.perf_counter() - start) * 1000
            route = _route_template(request)
            metrics.record_request(request.method, route, status, ms)
            if route != "/api/health" or status >= 400:  # keep uptime pings out of the logs
                log_event(
                    _req_logger,
                    "request",
                    level=logging.ERROR if status >= 500 else logging.INFO,
                    request_id=rid,
                    method=request.method,
                    route=route,
                    status=status,
                    duration_ms=round(ms, 1),
                )


def _scrub_sentry_event(event, hint):
    """Drop everything that could carry user content before it leaves the server."""
    event.pop("request", None)
    event.pop("user", None)
    for key in ("extra", "breadcrumbs", "contexts"):
        event.pop(key, None)
    return event


def init_sentry() -> bool:
    dsn = get_settings().sentry_dsn
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logging.getLogger("observability").warning("SENTRY_DSN set but sentry-sdk not installed")
        return False
    sentry_sdk.init(
        dsn=dsn,
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,  # locals could hold the user's text
        traces_sample_rate=0.0,
        release=get_settings().app_version,
        before_send=_scrub_sentry_event,
        before_breadcrumb=lambda crumb, hint: None,
    )
    return True
