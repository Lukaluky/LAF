# ADR-007: Structured JSON logs with request ids and Prometheus metrics

**Status:** Accepted (Milestone 4)

## Context
- The system now has three processes (API, outbox relay, notifier) plus RabbitMQ. A problem in one of them,
  for example the mail server being down, does not show up in the API at all.
- Plain text logs from three containers are hard to search and to connect to one user request.
- The team must notice failures without watching the logs all the time.

## Decision
- **Logs:** every process writes one JSON object per line to stdout (`shared/observability.py`) with `ts`, `level`,
  `service`, `logger`, `request_id`, `msg` and extra fields. Docker collects stdout (`docker compose logs`).
- **Request id:** a middleware reads or creates `X-Request-ID`, puts it into every log line of that request and
  returns it in the response, so an error shown to a user can be found in the logs.
- **Security events** are logged at WARNING: failed login (`reason`), throttled login, access denied (`actor`,
  `action`, `target`). Unexpected errors are logged with the stack trace and return `500` with the request id.
- **Metrics** with `prometheus_client`: the API exposes `/metrics`; the relay and notifier expose `:9100/metrics`;
  RabbitMQ exposes queue depths with its Prometheus plugin.
- **Prometheus** (in Docker Compose) scrapes them every 15 s and evaluates the alert rules in
  `deploy/prometheus/alerts.yml`.
- **Health:** `/health` (process alive) and `/ready` (database answers, otherwise `503`). Docker uses `/ready`.

## Reasons
- JSON lines can be filtered with standard tools and loaded into any log system later without code changes.
- Prometheus is free, runs as one container and is the common standard; counters cost almost nothing.
- Alert rules describe failures in project terms (emails in the DLQ, events not reaching RabbitMQ).

## Alternative considered
- **Plain text logs only:** no correlation between processes, no numbers to alert on.
- **Hosted APM (Sentry, Datadog):** paid or needs accounts and sends data outside the university (C3).
- **ELK stack:** much heavier than the whole system for a four-person team.

## Consequences
- Positive: one request can be followed across log lines; failures of the relay, notifier, broker or mail server are
  visible as metrics and alerts; health checks restart or hold dependent containers.
- Negative: alerts are visible in the Prometheus UI only (no Alertmanager / email to the team yet); logs are kept
  only as long as Docker keeps container logs; metrics are per process and reset on restart.
