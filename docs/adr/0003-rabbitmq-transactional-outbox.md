# ADR-003: Deliver domain events through RabbitMQ with a transactional outbox

**Status:** Accepted. Supersedes the "PostgreSQL job table instead of a message broker" part of ADR-001.
**Date:** November 2026 (Milestone 4)

## Context
- FR4/FR5: users get emails about found items and claim decisions. A new case: the finder sees the
  owner's student ID (for example on a lost student card). The owner must then get an email at
  `<student_id>@stu.sdu.edu.kz` without staff doing anything.
- Sending email is slow and the mail server can be down. A request (report item, approve claim)
  must not wait for it or fail because of it.
- ADR-001 rejected a broker because of constraint C3 (free hosting, four students). The system now
  runs with one `docker compose up`, which also starts RabbitMQ, so running a broker costs nothing extra.
- Writing to the database and publishing to a broker are two separate systems. If the API publishes
  directly, a crash between the commit and the publish loses the event, and a rollback after the
  publish sends an email about something that never happened.

## Decision
1. **Modules publish domain events**, not emails: `item.owner_identified`, `claim.submitted`,
   `claim.approved`, `claim.rejected` (`app/shared/events.py`).
2. **Transactional outbox.** The API writes the event into the `outbox` table in the same transaction
   as the business change. The event exists only if the change was committed.
3. **Outbox relay** (`python -m app.worker.relay`, its own container) reads unpublished rows with
   `FOR UPDATE SKIP LOCKED`, publishes them to the topic exchange `laf.events` with publisher
   confirms, and only then marks them published, in the same transaction.
4. **Notifier** (`python -m app.worker.notifier`, its own container) consumes the queue
   `notifications.email` (bound to `item.#`, `claim.#`), turns the event into an email and sends it over SMTP.
5. **Delivery is at-least-once, processing is idempotent.** Each message carries `message_id = outbox-<id>`.
   The notifier records processed ids in `processed_messages` (inbox) and skips ids it has already seen.
6. **Retries and dead letters.**
   - Temporary failure (SMTP down or timeout, DB unavailable): the message goes to
     `notifications.email.retry` with a header `x-attempt` incremented. That queue has a TTL
     (`LAF_RETRY_DELAY_MS`, default 10 s), and when it expires the message is dead-lettered back into
     `notifications.email`.
   - After `LAF_MAX_RETRIES` attempts (default 5), or on a permanent failure (malformed message,
     recipient refused), the message goes to `notifications.email.dlq` for manual inspection.
   - The original message is acked only after the retry or DLQ copy was confirmed by the broker.
7. Both workers reconnect with backoff if RabbitMQ or PostgreSQL restarts.

```
API ──(1 transaction)──▶ items/claims + outbox
                          │
relay ── SELECT … SKIP LOCKED ──▶ laf.events (topic) ──▶ notifications.email ──▶ notifier ──▶ SMTP
                                                          ▲            │ temporary error
                                                          └── TTL ── notifications.email.retry
                                                                       │ permanent / too many
                                                                       ▼
                                                               notifications.email.dlq
```

## Reasons
Events must not be lost, and a request must not wait for or fail because of the mail server.

## Alternatives considered
- **Keep the PostgreSQL job table (ADR-001).** Simplest option, but each new consumer (matching,
  reports, in-app notifications) would need its own polling and locking logic. Retries and dead
  letters would also have to be built by hand.
- **Publish directly from the API after commit.** Loses events if the process dies between the
  commit and the publish, and couples the request latency to the broker.
- **Celery.** Hides the broker behind task calls, which fits commands, not events. It also adds a
  framework the team would have to learn.

## Consequences
**Positive**
- No lost events: an event exists if and only if its business change was committed.
- Requests never wait for email. A mail server outage only delays emails, and retries are automatic.
- New consumers (for example matching for FR4) can bind their own queue to `laf.events` without
  touching the API.
- Duplicates are harmless because the notifier deduplicates by `message_id`.

**Negative**
- Three more containers to run (RabbitMQ, relay, notifier) and more moving parts to monitor
  (queue depth, DLQ size).
- Emails arrive with a small delay (relay poll interval of about 1 s).
- Idempotency is "check, send, record". If the notifier crashes after the SMTP server accepted the
  email but before the id was recorded, that one email can be sent twice. SMTP gives no way to
  dedupe on the receiving side, so this window is accepted.
- The retry delay is fixed per queue, not exponential.
