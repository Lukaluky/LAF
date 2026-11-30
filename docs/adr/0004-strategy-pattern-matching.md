# ADR-004: Score match suggestions with the Strategy pattern

**Status:** Accepted (Milestone 4)

## Context
FR4 asks for up to 5 candidate matches based on category, location, date and keywords. The criteria and
their weights are likely to change. QA2 forbids exposing private item details to non-staff.

## Decision
- Each criterion is a class with the same interface (`MatchStrategy.score` returns 0.0 to 1.0).
  `MatchScorer` combines them by weight: category 4, keywords 3, location 2, date 1.
- Date only improves the ranking; it never creates a match on its own.
- `MatchingService` reads items through `ItemService` only (ADR-001) and returns claimable items.
- Strategies receive a `Candidate` with public fields only.
- Suggestions are computed on request (`GET /matches`); nothing is stored.

## Reasons
Each rule is small and testable alone. A new criterion is a new class. Private details cannot influence
a score because the strategies never receive them.

## Alternatives considered
- **One scoring function with if statements:** shorter now, but every new criterion changes the same function.
- **PostgreSQL full-text ranking:** ties matching to one database and would not run on the SQLite used by tests.
- **Compute and store matches in a worker with email (original FR4):** needs stored lost reports, which are not built yet.

## Consequences
- Positive: testable, easy to extend, no new infrastructure, no private data leak through search.
- Negative: scores all public items in memory, so it will not scale to very large catalogues; word matching is
  exact (no typos or synonyms); owners are not notified about matches yet.
