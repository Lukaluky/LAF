# Observability plan

How the team knows what the system is doing and notices a failure. Design: [ADR-007](adr/0007-observability-logs-metrics.md).

## Logs
Every process (api, relay, notifier) writes **one JSON object per line** to stdout:

```json
{"ts": "2026-12-01T07:10:10", "level": "WARNING", "service": "api", "logger": "laf.identity",
 "request_id": "9f2c41d07a1b4e55", "msg": "login failed", "student_id": "220107143", "client": "172.18.0.9", "reason": "wrong_password"}
```

`request_id` comes from the `X-Request-ID` header (or is generated) and is returned in the response, so an error
a user reports can be found in the logs. Read logs with:

```bash
docker compose logs -f api relay notifier
docker compose logs api | grep '"level": "WARNING"'
```

| Event | Level | Service | Logged fields |
|---|---|---|---|
| Every HTTP request | INFO / WARNING (4xx) / ERROR (5xx) | api | method, path, status, duration_ms, client, request_id |
| Failed login (wrong password / unknown ID) | WARNING | api | student_id, client, reason |
| Login throttled (429) | WARNING | api | student_id, client |
| Access denied (student tries a staff action, non-finder uploads a photo) | WARNING | api | actor, action, target (also an audit-log row) |
| Unhandled exception | ERROR + stack trace | api | request_id |
| Readiness check failed (database down) | ERROR | api | error |
| Event published to RabbitMQ | INFO | relay | outbox id, event type |
| Database / RabbitMQ unavailable, reconnecting | WARNING | relay, notifier | error |
| Email sent / duplicate skipped / retry / moved to DLQ | INFO / WARNING / ERROR | notifier | message_id, attempt, outcome, recipient |

Business decisions (claim approved/rejected, report generated) and every denied attempt are also stored
permanently in the **audit log** table (staff: web app → Audit, or `GET /audit`).

## Metrics
Prometheus (http://localhost:9090) scrapes the API `/metrics`, relay and notifier `:9100/metrics` and RabbitMQ every 15 s.

| Metric | Meaning | Useful query |
|---|---|---|
| `laf_http_requests_total{method,route,status}` | Requests by route and status | `sum(rate(laf_http_requests_total{status=~"5.."}[5m]))` — server errors per second |
| `laf_http_request_duration_seconds` | Latency histogram (QA3: search ≤ 2 s) | `histogram_quantile(0.95, sum(rate(laf_http_request_duration_seconds_bucket{route="/items"}[5m])) by (le))` |
| `laf_auth_failures_total{reason}` | Failed and throttled logins | `sum(increase(laf_auth_failures_total[1h]))` — **failed logins per hour** |
| `laf_access_denied_total{action}` | Denied staff-only actions | `sum by (action)(increase(laf_access_denied_total[1d]))` |
| `laf_domain_events_written_total{type}` | Events written to the outbox | — |
| `laf_outbox_backlog` | Events not yet published (should return to 0 within seconds) | `laf_outbox_backlog` |
| `laf_notifications_total{outcome}` | sent / duplicate / retry / dead / ignored | `sum(increase(laf_notifications_total{outcome="retry"}[10m]))` |
| `rabbitmq_queue_messages{queue}` | Queue depth, including the DLQ | `rabbitmq_queue_messages{queue="notifications.email.dlq"}` |
| `up{job}` | Target reachable | `up == 0` |

## Alerts (Prometheus → Alerts tab)
Rules in [`deploy/prometheus/alerts.yml`](../deploy/prometheus/alerts.yml):

| Alert | Condition | What it means / first action |
|---|---|---|
| `ServiceDown` | a target is unreachable for 1 min | API, relay, notifier or RabbitMQ crashed → `docker compose ps`, `docker compose logs <service>` |
| `ApiServerErrors` | > 0.1 5xx responses/s for 5 min | bug or database problem → find `"level": "ERROR"` lines and their `request_id` |
| `EmailsInDeadLetterQueue` | DLQ not empty for 1 min | an email failed for good → inspect the message in RabbitMQ UI, fix, move it back |
| `EmailDeliveryRetrying` | > 5 retries in 10 min | mail server down or credentials wrong → notifier WARNING logs |
| `OutboxBacklogGrowing` | backlog > 50 for 5 min | relay or RabbitMQ is down; nothing is lost, events wait in the outbox |
| `LoginFailureSpike` | > 30 failed logins in 10 min | possible password guessing → check `client` in the login-failed logs |

## Health checks
- `GET /health` — the process is alive.
- `GET /ready` — the database answers; `503` otherwise. Docker uses `/ready` for the `api` health check, and
  relay, notifier and frontend start only after the API is healthy. `restart: unless-stopped` restarts crashed containers.

## How a failure is noticed — example walk-through (used in the demo)
**Mail server down:**
1. `docker compose stop mailpit`, then register an item with an owner student ID in the web app.
2. The request succeeds immediately (email is asynchronous).
3. Notifier logs `WARNING … attempt 0 failed: … No address associated with hostname`, then `retry`.
4. RabbitMQ UI shows 1 message in `notifications.email.retry`; `laf_notifications_total{outcome="retry"}` grows;
   after 5 retries the `EmailDeliveryRetrying` alert fires.
5. `docker compose start mailpit` → the next attempt logs `sent`, the email appears in Mailpit exactly once.
   If it stays down for all 5 retries the message moves to the DLQ and `EmailsInDeadLetterQueue` fires.

## Gaps
No Alertmanager (alerts are visible in the Prometheus UI, not sent to the team), no dashboard (Grafana could be
added on top of the same metrics), logs are kept only as long as Docker keeps container logs.
