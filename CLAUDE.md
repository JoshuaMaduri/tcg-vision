# TCG Vision: working rules for contributors and coding agents

## Project rules (from the master specification)

- Work one phase at a time. Do not start the next phase without explicit approval. Phase 0 is
  done; Phase 1 is described in `docs/phase-1-checklist.md`.
- The vision engine reports observations only. It must not write to the database, change
  frontend state or infer game actions.
- The game-state engine must not depend on a specific detection model.
- Preserve uncertainty. Never publish a low-confidence identity as confirmed. Use `UNKNOWN`,
  `NEEDS_REVIEW` and `UNKNOWN_ZONE`.
- Do not infer game actions (a Summon, for example) from movement alone. Emit neutral movement
  events.
- Tracker IDs are temporary and are never the same thing as game card instance IDs.
- Never expose hidden information (hands, face-down cards) without explicit player authorization.
- No hardcoded card data. No card artwork committed. No dependency on any TCG marketplace project.
- Every schema change gets an Alembic migration. `game_events` is append-only.
- Configuration comes from environment variables. Never commit secrets or `.env`.
- Do not report a feature as complete unless it is implemented **and** tested.

## Ask for approval before

Buying hardware, paid cloud or APIs, publishing anything publicly, using unlicensed artwork,
major architecture changes, making player information public, or adding AGPL or other
copyleft dependencies.

## Commands

```bash
make lint      # ruff + mypy --strict (backend, vision), eslint + tsc (frontend)
make test      # pytest + vitest
make up        # full stack in Docker, waits for health checks
```

Backend integration tests need `TCG_TEST_DATABASE_URL` and `TCG_TEST_REDIS_URL` pointing at a
**dedicated test database**, because they downgrade it.

## Phase report format

At the end of each phase report: what was completed, files created or changed, architecture
decisions, tests executed, test results, what is incomplete, known limitations, and recommended
next tasks.
