# Security plan

Assets: who gets a found item (a wrong handover gives someone else's laptop or student card away), the private
details used to prove ownership, students' identities and email addresses, staff rights.

## Risks and controls
| # | Risk (specific to FoundIt) | Control in the system | Where | Evidence |
|---|---|---|---|---|
| 1 | A student approves their own claim and takes an item that is not theirs | Only `staff`/`admin` can approve or reject; the role comes from the signed JWT, not from the request; the denied attempt is written to the audit log in the same transaction | `ClaimService._require_staff`, `shared/db.session_scope` | `test_non_staff_cannot_approve_and_attempt_is_audited`, `test_denied_approve_returns_403_and_audit_row_survives` |
| 2 | A student reads the private details of an item and copies them into a fake claim | `ItemPublicOut` has no private fields; only the finder and staff get `ItemStaffOut`; matching strategies never receive private fields | `items/api/schemas.py`, `matching/domain/strategies.py` | `test_full_flow_over_http`, `test_owner_student_id_writes_event_to_outbox_in_same_transaction` |
| 3 | Anyone forges an identity or role (Milestone 3 headers allowed `X-User-Role: staff`) | Login with bcrypt-hashed password; HS256 JWT with expiry; one dependency `get_current_user` on every route; students can never choose a role | `shared/auth.py`, `identity` module, ADR-006 | `test_invalid_input_and_missing_identity`, `test_staff_is_seeded_and_students_cannot_become_staff` |
| 4 | Password guessing on `/auth/login` | 5 failed attempts per student ID + client in 5 min → `429`; unknown IDs still pay the bcrypt cost (no user enumeration by timing); failures are logged and counted (`laf_auth_failures_total`, alert `LoginFailureSpike`) | `identity/infrastructure/throttle.py`, `IdentityService.login` | `test_login_is_throttled_after_repeated_failures` |
| 5 | Two people claim the same item at the same moment and both get a pending claim | `SELECT … FOR UPDATE` on the item row inside the claim transaction | `SqlAlchemyItemRepository.get(for_update=True)` | `tests/integration/test_two_simultaneous_claims_only_one_succeeds` (fails without the lock) |
| 6 | A malicious file is uploaded as a "photo" (e.g. an executable renamed to `.jpg`) or a huge file fills storage | Only the finder or staff can upload; the first bytes must match JPEG/PNG/WebP and the declared type; max 5 MB, max 3 per item; nginx `client_max_body_size 6m`; photos are served by MinIO, never by the API | `ItemService.add_photo`, `detect_photo_type`, `frontend/nginx.conf` | `test_photo_rules`, `test_file_renamed_to_jpeg_is_rejected` |
| 7 | Secrets leak through Git (DB, broker, MinIO, JWT, staff password) | All secrets come from `.env` (git-ignored); Compose refuses to start without them (`${VAR:?}`); with `LAF_ENVIRONMENT=production` the API refuses the development JWT secret, short secrets and the default staff password | `docker-compose.yml`, `.env.example`, `Settings.check_production_secrets` | `test_production_refuses_unsafe_secrets` |
| 8 | Internal services are reachable from the network (database, broker UI, metrics) | Only the web app (8080) and MinIO S3 (9000, presigned URLs) are published publicly; PostgreSQL, API, RabbitMQ UI, MinIO console, Mailpit and Prometheus are bound to `127.0.0.1`; the broker port is not published; containers run as non-root | `docker-compose.yml`, `backend/Dockerfile` | `docker compose ps` |
| 9 | Item ids are guessed one after another to scrape the catalogue | UUIDv4 ids for items, claims and photos | `domain/item.py`, `domain/claim.py` | `test_full_flow_over_http` |
| 10 | XSS or clickjacking in the web app | React escapes output; nginx sends `Content-Security-Policy` (`script-src 'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`; the token is kept in `sessionStorage` and cleared on `401` | `frontend/nginx.conf`, `frontend/src/api/client.ts` | response headers of http://localhost:8080 |
| 11 | CSV injection when staff open an exported report in Excel | Cells starting with `=`, `+`, `-`, `@` are escaped | `reports/domain/report.py` | `tests/test_reports.py` |

## Show one control during the demo
1. Log in as a student in the web app, open DevTools → Network, copy the token.
2. `POST /api/claims/{id}/approve` with that token → **403**.
3. Log in as staff → Audit → the row `approve_claim … denied` with the student's ID is there.

## Known gaps
| Gap | Planned control |
|---|---|
| Student IDs are not verified: someone can register with another student's ID and see items found for it | University SSO (OIDC) or a one-time code sent to `<id>@stu.sdu.edu.kz` |
| No TLS in the Compose setup | TLS terminating proxy (Caddy/Traefik) in front of nginx on a real host |
| JWT cannot be revoked before it expires (12 h) | Shorter tokens + refresh tokens, or a deny-list |
| The login throttle is in memory, per API process | Shared store (Redis) when running more than one API process |
| Photos are checked by signature but not re-encoded or virus-scanned | Re-encode images server-side |
