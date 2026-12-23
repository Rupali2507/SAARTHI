# SAARTHI Architecture

## Overview

SAARTHI is a field task execution and verification platform.
The backend provides APIs for workers, task packs and task sessions.

## Backend Structure

- `api/app/main.py`: FastAPI application and router registration.
- `api/app/api/`: HTTP endpoints.
- `api/app/core/`: Database configuration.
- `api/app/models/`: SQLModel database tables.
- `api/app/schemas/`: Request and response validation.
- `api/app/services/`: Business logic.
- `api/app/tests/`: Automated tests.
- `packs/`: JSON task pack definitions.

## Request Flow

Client
  |
  v
FastAPI Router
  |
  v
Schema Validation
  |
  v
Service Layer
  |
  v
SQLModel Session
  |
  v
SQLite Database

## Main Database Tables

### Worker
Stores worker information, role, phone number and active status.

### TaskPack
Stores task pack identifiers, versions, titles and JSON definitions.

### TaskSession
Connects a worker to a task pack and tracks execution status and timestamps.

### AuditLog
Stores events associated with task sessions.

## Task Pack Loading

1. Task pack JSON files are stored in `packs/`.
2. The loader reads and validates each JSON file.
3. Pydantic schemas validate the structure and relationships.
4. The service registers the validated packs in the database.
5. The API exposes registered packs to clients.

## API Routes

- `GET /health`
- `GET /version`
- `POST /workers/`
- `GET /workers/`
- `PATCH /workers/{worker_id}`
- `DELETE /workers/{worker_id}`
- `POST /task-packs/load`
- `GET /task-packs/`
- `POST /task-sessions/`
- `GET /task-sessions/{session_id}`
- `GET /task-sessions/worker/{worker_id}`

## Database Migrations

Alembic manages database schema migrations.
The application currently also creates missing tables during startup.
