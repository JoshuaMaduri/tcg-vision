# ADR 0002: The vision engine runs on the host, outside Docker Compose

- Status: Accepted
- Date: 2026-12-17

## Context
The vision engine needs direct, low-latency access to USB/UVC cameras and, ideally, a GPU or
Apple Silicon acceleration. Docker Desktop on macOS cannot pass through webcams or Metal.
The spec also requires video to be processed locally.

## Decision
`docker compose` runs PostgreSQL, Redis, backend and frontend. The vision engine runs natively
on the capture machine (Python venv) and talks to the backend over HTTP/WebSocket.

## Consequences
- Camera access and hardware acceleration work on macOS, Linux and Windows without special
  container setup.
- Developers need a local Python 3.12+ environment for vision work.
- A Linux container image for the engine can be added later for headless deployments.
