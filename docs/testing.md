# Automated testing

## Commands
```bash
cd backend
pip install -r requirements.txt
pytest                      # 79 unit + API tests (SQLite in memory, fakes for RabbitMQ, SMTP, MinIO)
```
Integration tests with a real PostgreSQL (needs `docker compose up -d`):
```bash
LAF_TEST_DATABASE_URL="postgresql+psycopg://laf:<POSTGRES_PASSWORD>@127.0.0.1:5433/laf_test" pytest -v   # 83 tests
```
Without `LAF_TEST_DATABASE_URL` the 4 integration tests are reported as skipped.
End-to-end check of the running Docker system: `python backend/scripts/demo_flow.py` (15 steps).

**Final result:** `83 passed` with PostgreSQL; `79 passed, 4 skipped` without it; demo script: `All checks passed`.

## Required categories
| Category | Test | Behaviour protected |
|---|---|---|
| Successful business operation | `test_api.py::test_full_flow_over_http` | Finder reports → owner claims → staff approves → item `RETURNED`, private details hidden, two events in the outbox |
| Successful business operation | `test_claim_flow.py::test_owner_claims_item_and_staff_approves_handover` | Same flow on the service layer with in-memory repositories |
| Validation / business-rule failure | `test_api.py::test_invalid_input_and_missing_identity` | No token → 401, bad token → 401, empty title / bad student ID → 422, date in the future → 409, unknown item → 404 |
| Validation / business-rule failure | `test_claim_flow.py::test_finder_cannot_claim_the_item_they_reported`, `test_finder_cannot_name_themselves_as_owner` | Finder cannot claim their own item |
| Edge case | `test_claim_flow.py::test_only_one_open_claim_and_returned_item_is_final` | Second claim on a pending item and any claim on a returned item are refused (State pattern) |
| Edge case | `test_item_states.py::test_transition_table` (16 cases) | Every (status, action) pair: allowed ones change the status, all others raise and leave it unchanged |
| Edge case | `test_reports.py::test_cross_month_return_counts_return_in_handover_month`, `test_empty_month_returns_zero_counts_and_none_average` | Month boundaries in reports |
| Repository / integration | `integration/test_postgres.py::test_repository_round_trip_keeps_uuid_photos_and_outbox` | SQLAlchemy repositories on real PostgreSQL: UUIDs, photos, outbox row |
| Repository / integration | `integration/test_postgres.py::test_migrations_match_the_models` | Alembic migrations create exactly the schema the models expect |
| Failure / resilience | `integration/test_postgres.py::test_two_simultaneous_claims_only_one_succeeds` | Row lock: two concurrent claims → exactly one claim (fails without the lock) |
| Failure / resilience | `integration/test_postgres.py::test_two_relays_publish_every_event_exactly_once` | Two relay processes never publish the same event twice (`SKIP LOCKED`) |
| Failure / resilience | `test_notifications.py::test_duplicate_message_sends_one_email` | Repeated event does not repeat the consumer effect (inbox table) |
| Failure / resilience | `test_notifications.py::test_temporary_failure_is_retried_until_limit_then_dead`, `test_retry_succeeds_after_server_recovers` | Unavailable mail server: retry, then dead-letter queue; recovery sends once |
| Failure / resilience | `test_notifications.py::test_relay_keeps_row_when_broker_fails` | Unavailable broker: event stays in the outbox and is published later |
| Failure / resilience | `test_resilience.py::test_failed_event_write_leaves_no_partial_claim` | Failed DB write in the middle of a request leaves no partial data (item status and claim rolled back) |
| Failure / resilience | `test_resilience.py::test_repeated_claim_request_does_not_create_a_second_claim` | Duplicate request does not repeat the operation |
| Failure / resilience | `test_api.py::test_denied_approve_returns_403_and_audit_row_survives` | Unauthorized user cannot approve; the denial is audited even though the request fails |
| Failure / resilience | `test_transactions.py::test_commit_happens_before_the_response_is_sent` | A client that gets `201` and sends the next request at once (register → login) always sees its own data |
| Failure / resilience | `test_platform.py::test_ready_returns_503_when_database_is_down` | Unavailable database is reported by `/ready` (Docker marks the API unhealthy) |
| Security | `test_platform.py::test_login_is_throttled_after_repeated_failures` | Password guessing → 429, even with the right password afterwards |
| Security | `test_claim_flow.py::test_file_renamed_to_jpeg_is_rejected`, `test_photo_rules` | Only real images, ≤ 5 MB, ≤ 3, only finder or staff |
| Security | `test_platform.py::test_production_refuses_unsafe_secrets` | Production refuses development secrets |
| Security | `test_reports.py::test_csv_formula_injection_is_neutralized` | Exported CSV cannot run formulas in Excel |

## Test files
| File | Tests | Focus |
|---|---|---|
| `tests/test_api.py` | 5 | HTTP end-to-end with SQLite |
| `tests/test_auth.py` | 3 | Registration, login, roles |
| `tests/test_claim_flow.py` | 10 | Claims, owner-identified event, photo rules |
| `tests/test_item_states.py` | 16 | State pattern transition table |
| `tests/test_matching.py` | 10 | Strategy-based suggestions |
| `tests/test_reports.py` | 12 | Template Method reports and export |
| `tests/test_notifications.py` | 10 | Relay, retries, DLQ, idempotency |
| `tests/test_resilience.py` | 2 | Rollback and duplicate requests |
| `tests/test_platform.py` | 10 | Throttling, health, metrics, request id, pagination, config safety |
| `tests/test_transactions.py` | 1 | Commit before the response |
| `tests/integration/test_postgres.py` | 4 | Real PostgreSQL: migrations, repositories, concurrency |
