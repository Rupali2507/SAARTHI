# SAARTHI Architecture

## Overview

SAARTHI guides a field worker through a task-pack checklist by text or voice, stores evidence for recorded values and keeps a hash-chained audit log.

## Components and data flow

```mermaid
flowchart LR
  Phone[Worker phone / Reviewer browser] --> Web[Next.js web app]
  Web -->|REST, /api-proxy for phone testing| API[FastAPI routers]
  API --> Services[Service layer]
  Packs[packs/*.json and assets] --> Services
  Services --> DB[(SQLite)]
  Services --> Files[Uploaded audio, photos and documents]
  Services -->|convert to 16 kHz WAV| FF[ffmpeg]
  Services -->|quality checks| CV[OpenCV]
  Services -->|PDF pages| PDF[PyMuPDF]
  Services -->|printed text| OCR[Tesseract, eng and hin]
  Services -->|speech to text| STT[faster-whisper local, or Groq Whisper]
  Services -->|intent fallback, rephrasing| LLM[LLM API, Groq by default]
  Services -->|optional photo description| Vision[Groq vision model]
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

Worker, TaskPack, TaskSession, StepStatus, Observation, Evidence, Region, Message, AuditLog and CallMetric.

## Rules, calculations and conflicts

- Rules and calculations come from the task pack. No model takes part.
- When a value or a required photo changes, only the rules and calculations that use it
  are run again (`rule_runner.py`). New results go into the audit log with their inputs.
- Two different readings of one field are a conflict until the worker settles it: by saying
  "that was wrong", by deciding on a finding with a reason, or by resolving the conflict.
  The field shows `conflicting` meanwhile, and every earlier value stays in history.
- The suggested side follows this order: typed and confirmed, text read from a picture
  with confidence of 0.8 or more, voice, less certain picture text, then the model.
  It is only a suggestion; the worker decides.

## Voice flow

1. The browser records audio and uploads it as evidence.
2. The API converts it with ffmpeg and measures audio quality.
3. A recording that fails the check is not sent to speech recognition.
4. Speech is transcribed. Groq is used when `STT_PROVIDER=groq`, with local faster-whisper as the fallback; otherwise transcription is local.
5. The copilot reads a value back. It is saved only after a yes.
6. If transcription fails, the worker is asked to type.

## Photo and document flow

1. The worker takes or chooses a photo, or uploads a PDF, JPG or PNG document.
2. Location metadata is removed from images. Original PDFs are kept unchanged.
3. Photos and document pages get quality checks. Rejected ones stay on record with a reason.
4. A step with required photos cannot be completed until they are accepted or the worker records why they could not be taken.
5. Text is read from a PDF's text layer, or with Tesseract.
6. The worker can mark a box around a reading, or blur part of their own photo. Blurring deletes the unblurred files.
7. Files supplied by a task pack are attached as reference evidence and never count as the worker's own photos.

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
- `POST /task-sessions/{id}/steps/{step_id}/photo-exception`
- `/task-sessions/{id}/evidence/{evidence_id}/ocr`, `regions`, `describe`, `blur`

## Migrations

Alembic manages schema migrations. The app also creates missing tables at startup.