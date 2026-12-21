# ADR 0003: Schema conventions (text enums, append-only events, deferred vector index)

- Status: Accepted
- Date: 2026-12-17

## Decision
1. Status, zone, orientation and visibility values are `varchar`, validated by domain-layer enums
   rather than PostgreSQL enums. Adding a game system or zone type then needs no enum migration.
2. `game_events` is append-only, enforced by a trigger that raises on `UPDATE` and `DELETE`.
   Corrections are new events (`PLAYER_CORRECTION`), not edits.
3. `card_embeddings.embedding` is an unconstrained `vector`, with a `dimensions` column. The
   HNSW/IVFFlat index needs a fixed dimension, so it is created in Phase 2, once an embedding
   model is selected by evaluation.
4. All foreign keys are `ON DELETE RESTRICT`. Data retention (for example observation purging)
   will be an explicit, auditable job, not a cascade side effect.
5. Constraint names follow a deterministic naming convention, so migrations are reviewable.

## Consequences
- Invalid values are possible at the SQL level if the domain layer is bypassed. Accepted for
  flexibility; check constraints can be added once value sets stabilise.
- Deleting a game with events requires a deliberate admin procedure that disables the trigger.
