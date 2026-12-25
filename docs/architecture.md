# SAARTHI Architecture

## Overview

SAARTHI guides a field worker through a task-pack checklist by text or voice, stores evidence for recorded values and keeps a hash-chained audit log.

## Components and data flow

```mermaid
flowchart LR
  Phone[Worker phone / Reviewer browser] --> Web[Next.js web app]
  Web -->|REST, /api-proxy for phone testing| API[FastAPI routers]
  API --> Services[Service layer]
  Packs[packs/*.json] --> Services
  Services --> DB[(SQLite)]
  Services --> Files[Uploaded audio files]
  Services -->|convert to 16 kHz WAV| FF[ffmpeg]
  Services -->|speech to text| STT[faster-whisper local, or Groq Whisper]
  Services -->|intent fallback, rephrasing| LLM[LLM API, Groq by default]
```

## Code layout

- `web/src/app/`: pages (worker home, task screen, reviewer dashboard, audit viewer).
- `web/src/components/`, `web/src/lib/`: checklist, chat, voice recording, settings, API client.
- `api/app/api/`: HTTP endpoints.
- `api/app/services/`: business logic.
- `api/app/models/`, `api/app/schemas/`: database tables, request and response validation.
- `api/app/core/`: database setup and request timing.
- `api/tests/`: automated tests.
- `scripts/`: speech evaluation, smoke test, voice try-out, phone tunnel.

## Database tables

Worker, TaskPack, TaskSession, StepStatus, Observation, Evidence, Message, AuditLog and CallMetric.

## Voice flow

1. The browser records audio and uploads it as evidence.
2. The API converts it with ffmpeg and measures audio quality.
3. A recording that fails the check is not sent to speech recognition.
4. Speech is transcribed. Groq is used when `STT_PROVIDER=groq`, with local faster-whisper as the fallback; otherwise transcription is local.
5. The copilot reads a value back. It is saved only after a yes.
6. If transcription fails, the worker is asked to type.

## Main API routes

- `GET /health`, `GET /version`, `GET /metrics`
- `/workers/`: list, create, update, delete
- `POST /task-packs/load`, `GET /task-packs/`
- `/task-sessions/`: create, list, read, `steps/{step_id}/move`, `submit`
- `/task-sessions/{id}/fields`: read, save, `not-observed`, `history`
- `/task-sessions/{id}/messages` and `messages/voice`
- `/task-sessions/{id}/evidence`, `evidence/upload`, `transcribe`
- `/task-sessions/{id}/timeline`, `audit/verify`, `metrics`
- `GET /evidence/{id}`, `GET /evidence/{id}/file`

## Migrations

Alembic manages schema migrations. The app also creates missing tables at startup.