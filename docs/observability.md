# Observability plan

## Events recorded today
| Event | Where |
|---|---|
| Denied approve, reject, claim list and photo upload; allowed approve and reject | audit log table, `GET /audit` (staff) |
| Event published to RabbitMQ | relay log |
| Email sent, retried, rejected or malformed message | notifier log |
| RabbitMQ, database or MinIO unavailable | relay, notifier and API warnings |
| Every HTTP request with its status code (including 401) | uvicorn access log |

```bash
docker compose logs -f api relay notifier
```

## Metrics
- **Messages in `notifications.email.dlq`** (target 0): RabbitMQ management, http://localhost:15672.
- **Unpublished events** (should return to 0 within seconds):
  `docker compose exec postgres psql -U laf -d laf -c "select count(*) from outbox where published_at is null;"`

## How a failure is noticed
- Mail server down: notifier logs warnings, messages move to the retry queue, and after 5 retries to the DLQ.
  A staff member checks the DLQ.
- RabbitMQ down: the relay logs reconnect warnings and unpublished events grow; nothing is lost.
- API down: the Compose health check on `/health` marks the container unhealthy.

## Gaps
No automatic alerts or dashboard. `/health` does not check the database. Failed logins appear only in the access log.
