# ADR-002: Model the found-item lifecycle with the State pattern

**Status:** Accepted
**Date:** November 2026 (Milestone 3)

## Context
A found item moves through statuses: `AVAILABLE → CLAIM_PENDING → RETURNED`, a rejected claim returns it to
`AVAILABLE`, and after 90 days without a claim it becomes `FLAGGED` (FR6) but can still be claimed.
Four actions (submit claim, approve claim, reject claim, flag unclaimed) are each allowed only in some statuses.
QA2 requires that an item is never released or changed in a way the rules do not allow.

With a direct solution every service method needs its own `if status == ...` chain. That logic is repeated in
four methods (and later in the worker), a missed branch silently allows an illegal change (e.g. a second claim
on a pending item, or a claim on a returned item), and adding `DISPOSED`/`ARCHIVED` later would mean editing
every method.

## Decision
Use the **State** pattern (GoF) in `backend/app/modules/items/domain/states.py`:

- `Item` is the **Context**. It stores `status` and delegates each action to `item.state`.
- `ItemState` is the base **State**. Every action raises `InvalidTransition` by default.
- `AvailableState`, `ClaimPendingState`, `FlaggedState`, `ReturnedState` are **Concrete States**. Each one overrides only
  the actions it allows and sets the next status.
- State objects hold no data, so one shared instance per status is used (`STATES` dict). Only `status` is persisted.

The `Claim` entity has a single decision (`PENDING → APPROVED | REJECTED`) and keeps a simple guard; the pattern is
not applied there because it would add classes without removing any branching.

## Alternatives considered
- **`if/elif` on status in `ItemService`** — rejected: rules scattered across methods, easy to miss a case (QA2),
  every new status touches every method.
- **Transition table (dict of `(status, action) → status`)** — close second. Rejected because transitions also have
  side effects (approve records `returned_to`/`returned_at`) and per-state properties (`publicly_listed`), which fit
  naturally in a class but would need extra callbacks in a table. We still use a table in the tests to check every pair.
- **State machine library** (e.g. `transitions`) — rejected: extra dependency for 4 states and puts framework code into
  the domain layer, which ADR-001 forbids.

## Consequences
**Positive**
- All lifecycle rules live in one file; `ItemService` and `ClaimService` contain no status checks.
- Forbidden actions fail the same way everywhere (`InvalidTransition` → HTTP 409).
- A new status is one new class plus one entry in `STATES`; existing states do not change.
- The full 4×4 (state × action) table is tested in `tests/test_item_states.py`.

**Negative**
- Five classes instead of one method with branches; new members must learn the pattern.
- The allowed transitions are spread over several small classes; the diagram in the module docstring and
  `docs/architecture/claim-flow-class-diagram.png` are needed to see the whole picture.
