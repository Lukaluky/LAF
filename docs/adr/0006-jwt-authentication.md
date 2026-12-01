# ADR-006: Authenticate with student ID + password and short-lived JWTs

**Status:** Accepted (Milestone 4). Replaces the `X-User-Id` / `X-User-Role` header stub of Milestone 3.

## Context
- In Milestone 3 any HTTP client could send `X-User-Role: staff` and approve claims. QA2 requires that only staff
  release items and that private details stay hidden.
- University SSO (the target in ADR-001) is not available to the team.
- Notifications must reach `<student_id>@stu.sdu.edu.kz`, so the student ID must be the user identity.
- The API runs behind nginx and may run as several processes later, so it should not keep server sessions.

## Decision
- `identity` module: `POST /auth/register` (9-digit student ID, password of at least 8 characters, always role
  `student`) and `POST /auth/login`. Passwords are hashed with **bcrypt**.
- Login returns a **JWT (HS256)** with `sub` = student ID, `role` and `exp` (12 h). The secret comes from `LAF_JWT_SECRET`.
- Every route depends on the one function `shared/auth.get_current_user`; role and ownership checks stay in the
  application services, and denied attempts are written to the audit log (ADR-001).
- The staff account is created at start from `LAF_STAFF_ID` / `LAF_STAFF_PASSWORD`. Students can never choose a role.
- **Brute-force protection:** after 5 failed logins for the same student ID from the same client in 5 minutes,
  `/auth/login` answers `429`. Unknown IDs still run bcrypt, so response time does not reveal which IDs exist.
- With `LAF_ENVIRONMENT=production` the API refuses to start with the development JWT secret, a secret shorter
  than 32 characters, or the default staff password.

## Reasons
- Stateless tokens need no session table and work through nginx and several API processes.
- One dependency (`get_current_user`) keeps a single place to replace with SSO later.
- bcrypt is slow on purpose, so a leaked database does not reveal passwords quickly.

## Alternative considered
- **Server-side sessions with cookies:** needs a session store and CSRF protection; no benefit for an SPA + API.
- **Keep the header stub:** rejected, anyone can become staff (QA2).
- **University SSO (OIDC):** best option, but not available to a student team; the design keeps it possible.

## Consequences
- Positive: real authentication, staff rights cannot be forged, the throttle limits password guessing,
  unsafe production configuration fails fast.
- Negative: a JWT cannot be revoked before it expires (12 h). The throttle is in memory, so it resets on restart
  and is per API process (a shared store such as Redis is needed when scaling out). Student IDs are not
  verified, so someone can register with another student's ID until SSO or email verification exists.
