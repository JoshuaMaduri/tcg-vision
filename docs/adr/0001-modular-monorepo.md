# ADR 0001: Modular monorepo with three independently testable packages

- Status: Accepted
- Date: 2026-12-17

## Context
The spec asks for a modular, service-oriented design without unnecessary microservices during
the MVP, and an independently runnable vision engine.

## Decision
One repository with three packages, each with its own dependencies, linting, tests and CI job:
`backend/` (FastAPI and the future game-state engine), `vision/` (CV engine) and `frontend/`
(Next.js). The game-state engine starts as a module inside the backend, not a separate service.
The vision engine shares no code with the backend. They communicate only through the versioned
JSON observation contract.

## Consequences
- One clone and one CI pipeline. Each package can still be built, tested and deployed alone.
- The observation contract is defined in `vision/` and must be mirrored by the backend's API
  schema in Phase 3. A contract test will guard drift. A shared package was not created, to avoid
  coupling the backend's release cycle to CV dependencies.
- The game-state engine can be split out later if load requires it, since its inputs are already
  plain contracts.
