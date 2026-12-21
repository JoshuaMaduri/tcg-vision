# TCG Vision architecture

This document describes the target architecture and what exists today. Decisions with real
trade-offs are recorded as ADRs in [adr/](adr/).

## 1. Principles

1. **Vision observes; the game-state engine decides.** The vision engine emits observations with
   confidence scores. It never writes to the database, never decides game actions and never
   talks to frontend components.
2. **Uncertainty is a first-class state.** `UNKNOWN`, `NEEDS_REVIEW` and `UNKNOWN_ZONE` are
   valid, persisted outcomes. Nothing is promoted to confirmed on a score alone.
3. **Replaceable stages.** Every pipeline stage sits behind a typed interface, so models,
   trackers and cameras can be swapped without rewriting other stages.
4. **Resolution-independent coordinates.** After calibration, positions are in normalized
   playmat coordinates: (0, 0) is the top-left of the mat, (1, 1) the bottom-right.
5. **Private by default.** Hidden information (hands, face-down cards) is only disclosed with
   explicit player authorization, enforced by a visibility policy that is separate from
   recognition.
6. **Local video.** Frames are processed on the capture machine. Continuous video is not
   uploaded.

## 2. System overview

```
 ┌──────────────── host machine (camera access) ────────────────┐
 │  vision/  tcg_vision_engine                                  │
 │  capture → detect → crop → recognize → track → project       │
 │                                  │ FrameObservations (JSON)  │
 └──────────────────────────────────┼───────────────────────────┘
                                    │ HTTP POST /api/v1/vision/observations  (Phase 3+)
 ┌──────────────── docker compose ──▼───────────────────────────┐
 │  backend/  FastAPI                                           │
 │   ├─ API layer (REST + WebSocket /ws/v1/games/{id})          │
 │   ├─ game-state engine  (observations → state + events)      │
 │   ├─ visibility policy  (what each role may see)             │
 │   └─ persistence        (SQLAlchemy, Alembic)                │
 │        │                     │                               │
 │   PostgreSQL + pgvector   Redis (cache, event fan-out)       │
 │                                                              │
 │  frontend/  Next.js: dashboard, playmat, spectator,          │
 │             /broadcast/game/{id} OBS browser source          │
 └──────────────────────────────────────────────────────────────┘
```

### Processing pipeline (target)

| Stage | Owner | Input → output |
| --- | --- | --- |
| Camera capture | vision `FrameSource` | device → `Frame` (timestamped) |
| Card detection | vision `CardDetector` | `Frame` → `Detection[]` (box, corners, confidence) |
| Card extraction | vision | `Detection` → perspective-corrected crop |
| Card recognition | vision `CardRecognizer` | crop → `RecognitionResult` (top-k candidates, status) |
| Object tracking | vision `Tracker` | `Detection[]` → `TrackedDetection[]` (temporary tracking IDs) |
| Position calculation | vision `PlaymatProjector` | pixels → `CardPosition` (normalized) |
| Zone classification | backend game-state engine | position + zone polygons → zone or `UNKNOWN_ZONE` |
| Game state engine | backend | observations → card instances, state, events |
| Event processor | backend | events → Redis → WebSocket clients |
| Interfaces | frontend | state filtered by visibility policy |

Zone classification sits in the backend, not the vision engine: zones are game configuration,
and keeping them out of the vision engine keeps it game-agnostic.

## 3. Components

### 3.1 Vision engine (`vision/`)

- Standalone Python package, `tcg-vision-engine` CLI. Runs on the host, not in Docker (ADR 0002).
- `contracts.py`: the versioned observation contract (`FrameObservations`, `CardObservation`,
  `RecognitionResult`, ...). Validators enforce the uncertainty rules: an `UNKNOWN` result can
  carry candidates but never an identity, and machine recognitions must report a score.
- `interfaces.py`: `Protocol`s for each pipeline stage.
- Phase 0 contains no CV code and no OpenCV/YOLO dependencies.

### 3.2 Backend (`backend/`)

- FastAPI app factory (`app/main.py`), settings from env (`app/core/config.py`), JSON structured
  logging (`app/core/logging.py`).
- Health: `/health/live` and `/health/ready` (PostgreSQL + Redis, per-check timeout, 503 when
  degraded). Also mounted under `/api/v1`.
- Persistence: SQLAlchemy 2 (async, psycopg 3) and Alembic. See section 4.
- Not built yet: game/vision/card endpoints, WebSocket, auth, game-state engine.

### 3.3 Frontend (`frontend/`)

- Next.js (App Router, TypeScript, Tailwind), standalone output for Docker.
- Today: a status page polling backend readiness, plus `/api/health` for the container probe.
- Planned routes: player dashboard, digital playmat, spectator view, `/broadcast/game/{id}`.

## 4. Data model

The initial schema (migration `d689ebfb247b`) creates every table in spec section 8. Additions
to the spec's column lists, and why:

| Table | Addition | Reason |
| --- | --- | --- |
| `games` | `game_system` | Multi-game support without a schema change |
| `card_catalogue` | `game_system`, `data_source`, `ingested_at`, `source_updated_at` | Provider independence and ingestion tracking (spec §9) |
| `game_card_instances` | `previous_zone`, `face_state`, `recognition_status`, `recognition_confidence` | State fields required by spec §7 |
| `game_card_instances` | `catalogue_card_id` nullable | Unrecognised cards are a valid state |
| `game_zones` | `player_id` nullable | Shared zones (Extra Monster Zones) |
| `card_embeddings` | `reference_image_key`, `dimensions` | Several artworks per card; model-agnostic vectors |
| `recognition_reviews` | `created_at`, `reviewed_at` | Audit trail |

Conventions:

- Status, zone and visibility values are stored as text and validated in the domain layer, so
  new games or zones need no enum migrations.
- `game_events` is append-only, enforced by a PostgreSQL trigger that rejects `UPDATE` and
  `DELETE`. Its bigint identity key is the total order used for replay.
- `card_observations` and `game_events` use bigint identity keys (high volume, ordered).
- Foreign keys are `ON DELETE RESTRICT`. Retention will be handled by explicit policies, not
  cascades.
- `card_embeddings.embedding` is a dimensionless `vector` until a model is chosen. The ANN index
  is added in Phase 2 (ADR 0003).
- Identifier separation: tracker `tracking_id` (temporary, per vision session) is never used
  as `game_card_instances.id` (permanent within a game). Reconciliation between them belongs to
  the game-state engine.

## 5. Configuration and environments

- Everything comes from environment variables (`TCG_*` backend, `TCG_VISION_*` vision,
  `NEXT_PUBLIC_API_URL` frontend), documented in `.env.example`.
- `NEXT_PUBLIC_API_URL` is baked in when the frontend image is built.
- Docker publishes ports on `127.0.0.1` only. Host ports are configurable; defaults avoid a local
  PostgreSQL on 5432.

## 6. Quality gates

| Area | Lint / types | Tests |
| --- | --- | --- |
| backend | ruff, mypy `--strict` | pytest: unit + integration (real Postgres/Redis, migration round-trip, drift check, append-only trigger) |
| vision | ruff, mypy `--strict` | pytest: contract invariants, CLI |
| frontend | eslint, tsc | vitest: health client |
| stack | — | CI compose smoke test: build, `--wait` on health checks, curl probes |

## 7. Not yet decided

- Embedding model and vector dimension (Phase 2 evaluation).
- Auth mechanism for the player, spectator, operator and admin roles (before Phase 5 exposes
  game data).
- Observation transport: HTTP batches vs a WebSocket stream (decided in Phase 3 from latency
  measurements).
- Card data provider licensing for anything beyond local development.
