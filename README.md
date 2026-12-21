# TCG Vision

Physical-to-digital infrastructure for trading card games. An overhead camera watches a physical
game; computer vision detects, identifies and tracks the cards; a game-state engine turns those
observations into a live digital game that players, spectators and OBS overlays can follow.

The first supported game is **Yu-Gi-Oh!**. The architecture is game-agnostic so other TCGs can
be added later.

> **Status: Phase 1 in progress.** Phase 0 (foundation) is complete. Camera capture, file replay
> and preprocessing exist; the card detector waits on a licence decision. Progress is tracked in
> [docs/phase-1-checklist.md](docs/phase-1-checklist.md).

## Repository layout

```
backend/    FastAPI API, persistence (SQLAlchemy + Alembic), future game-state engine
vision/     Local computer-vision engine (runs on the host, needs camera access)
frontend/   Next.js app: dashboard, playmat, spectator view, OBS overlay (future)
docs/       Architecture, decision records (ADRs), phase checklists
.github/    CI workflow
```

## Prerequisites

| Tool | Version | Used for |
| --- | --- | --- |
| Docker + Compose | 27+ / v2 | Running PostgreSQL, Redis, backend, frontend |
| Python | 3.12+ | Backend and vision engine development |
| Node.js | 22+ | Frontend development |

## Quick start (full stack in Docker)

```bash
cp .env.example .env
docker compose up -d --build --wait
```

| Service | URL |
| --- | --- |
| Frontend | http://localhost:3000 |
| Backend API docs | http://localhost:8000/docs |
| Backend readiness | http://localhost:8000/health/ready |
| PostgreSQL | `localhost:5433` (host port; avoids clashing with a local Postgres) |
| Redis | `localhost:6380` |

The backend applies database migrations automatically on startup. Stop with
`docker compose down` (add `-v` to also delete the database volume).

## Local development

```bash
make setup         # venvs for backend/ and vision/, npm ci for frontend/, creates .env
docker compose up -d --wait postgres redis
make migrate       # alembic upgrade head
cd backend && .venv/bin/uvicorn app.main:app --reload
cd frontend && npm run dev
cd vision && .venv/bin/tcg-vision-engine info
```

### Vision engine commands

```bash
cd vision
.venv/bin/tcg-vision-engine cameras                       # list cameras (macOS asks for camera permission)
.venv/bin/tcg-vision-engine preview 0                     # live preview from camera 0, press q to quit
.venv/bin/tcg-vision-engine preview path/to/clip.mp4      # replay a recording or an image folder
.venv/bin/tcg-vision-engine preview 0 --headless --max-frames 300   # measure capture FPS, no window
```

`tcg-vision-engine capture` takes tagged dataset photos; see [docs/dataset.md](docs/dataset.md).

The preview reports the resolution and frame rate the camera actually delivers, which is often
not what was requested. No card detector is wired in yet.

## Health checks

| Endpoint | Meaning |
| --- | --- |
| `GET /health/live` (also `/api/v1/health/live`) | The backend process is running. Never touches dependencies. |
| `GET /health/ready` (also `/api/v1/health/ready`) | PostgreSQL and Redis respond. Returns **503** with per-dependency detail if either fails. |
| `GET :3000/api/health` | The frontend server is running. |

## Testing and linting

```bash
make lint          # ruff, mypy (strict), eslint, tsc
make test          # pytest (backend, vision) + vitest (frontend)
```

Backend integration tests run migrations against a real database and are skipped unless these
are set. **They downgrade the target database to empty, so use a dedicated test database:**

```bash
docker compose exec postgres psql -U tcg -d tcg_vision -c "CREATE DATABASE tcg_vision_test"
export TCG_TEST_DATABASE_URL=postgresql+psycopg://tcg:tcg_dev_password@localhost:5433/tcg_vision_test
export TCG_TEST_REDIS_URL=redis://localhost:6380/1
make backend-test
```

CI (`.github/workflows/ci.yml`) runs all of the above, plus a Docker Compose smoke test that
starts the whole stack and checks the health endpoints.

## Configuration

All configuration comes from environment variables; see [.env.example](.env.example). Backend
variables use the `TCG_` prefix, vision engine variables use `TCG_VISION_`. `.env` is git-ignored;
never commit secrets.

## Database migrations

```bash
cd backend
.venv/bin/alembic revision --autogenerate -m "describe the change"   # then review the file
.venv/bin/alembic upgrade head
```

Every schema change needs a migration. The integration tests fail if models and migrations drift.

## Documentation

- [Architecture](docs/architecture.md)
- [Decision records](docs/adr/)
- [Phase 1 checklist](docs/phase-1-checklist.md)
- [Contributor and agent rules](CLAUDE.md)

## Data and licensing

Card artwork and metadata from public sources are **not** assumed to be licensed for
redistribution. The catalogue is provider-independent; no card data or artwork is committed to
this repository. Raw camera footage is processed locally and is never uploaded or kept
indefinitely by default.
