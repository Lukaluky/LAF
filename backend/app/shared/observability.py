"""Structured JSON logs with a request id, and Prometheus metrics (ADR-007)."""
import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

request_id: ContextVar[str] = ContextVar("request_id", default="-")

HTTP_REQUESTS = Counter("laf_http_requests_total", "HTTP requests", ["method", "route", "status"])
HTTP_LATENCY = Histogram("laf_http_request_duration_seconds", "HTTP request latency", ["route"],
                         buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5))
AUTH_FAILURES = Counter("laf_auth_failures_total", "Failed logins", ["reason"])
ACCESS_DENIED = Counter("laf_access_denied_total", "Requests denied by a role or ownership check", ["action"])
EVENTS_WRITTEN = Counter("laf_domain_events_written_total", "Domain events written to the outbox", ["type"])
EVENTS_PUBLISHED = Counter("laf_outbox_events_published_total", "Outbox events published to RabbitMQ", ["type"])
OUTBOX_BACKLOG = Gauge("laf_outbox_backlog", "Outbox events not yet published")
NOTIFICATIONS = Counter("laf_notifications_total", "Notification messages by outcome", ["outcome"])


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self._service = service

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "service": self._service,
            "logger": record.name,
            "request_id": request_id.get(),
            "msg": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False, default=str)


def configure_logging(service: str, level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for noisy in ("pika", "uvicorn.access", "botocore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def log_event(logger: logging.Logger, level: int, msg: str, **fields) -> None:
    logger.log(level, msg, extra={"fields": fields})


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns X-Request-ID, logs one line per request and records HTTP metrics."""

    _log = logging.getLogger("laf.http")

    async def dispatch(self, request: Request, call_next) -> Response:
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        token = request_id.set(rid)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            elapsed = time.perf_counter() - start
            route = getattr(request.scope.get("route"), "path", "unmatched")
            if route not in ("/metrics", "/health", "/ready"):
                HTTP_REQUESTS.labels(request.method, route, str(status)).inc()
                HTTP_LATENCY.labels(route).observe(elapsed)
                level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
                log_event(self._log, level, f"{request.method} {route} {status}",
                          method=request.method, path=request.url.path, status=status,
                          duration_ms=round(elapsed * 1000, 1),
                          client=request.client.host if request.client else None)
            request_id.reset(token)
