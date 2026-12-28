# SAARTHI

**An AI-powered field task execution and verification platform.**

SAARTHI aims to simplify field operations by providing structured task workflows, worker management, task execution tracking, and verification. It uses configurable task packs to define field activities, required information, evidence, and validation rules.

## Features

- **Worker Management:** Create, view, update, and deactivate workers.
- **Task Pack Management:** Define field workflows using structured JSON task packs.
- **Task Pack Validation:** Validate task pack definitions before storing them.
- **Task Session Management:** Create and track field task sessions.
- **Database Management:** Store workers, task packs, sessions, and audit logs.
- **REST API:** Backend services built using FastAPI.
- **Automated Testing:** Validate core functionality using Pytest.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Data Models | SQLModel |
| Database | SQLite |
| Data Validation | Pydantic |
| Database Migrations | Alembic |
| API Documentation | Swagger UI |
| Testing | Pytest |
| Code Quality | Ruff |

## Project Structure

```text
SAARTHI/
│
├── api/
│   ├── app/
│   │   ├── api/                 # API endpoints
│   │   ├── core/                # Database configuration
│   │   ├── models/              # Database models
│   │   ├── schemas/             # Request and response schemas
│   │   ├── services/            # Application logic
│   │   └── main.py              # FastAPI application
│   │
│   ├── alembic/                 # Database migrations
│   ├── tests/                   # Automated tests
│   └── requirements.txt         # Python dependencies
│
├── packs/                       # Sample task pack definitions
│   ├── sample_service_visit.json
│   └── sample_equipment_check.json
│
├── docs/                        # Project documentation
├── web/                         # Frontend application
├── alembic.ini                  # Alembic configuration
├── pyproject.toml               # Ruff configuration
└── README.md
```

## Getting Started

## Authentication and workspaces

Worker accounts are created from the sign-in page with a phone number and password. The account is signed in immediately and its role is always `worker`. Each worker sees only task packs assigned to that account and their own task sessions. A new account starts empty and can use **Start your task** to upload a checklist.

The public demo action signs in to the existing demo worker. The migration marks the existing Isha account as the demo account and assigns the task packs that were already in the database to Isha only. The demo account remains separate from newly registered workers.

Reviewer accounts are provisioned from the server environment with this command. They cannot be created from the public sign-up form.

```bash
./.venv/bin/alembic upgrade head
./.venv/bin/python scripts/create_reviewer.py --name "Reviewer Name" --phone "9876500000"
```

Reviewers sign in with the same phone-and-password form and land in the reviewer workspace. Their API role is loaded from the database. The browser no longer selects or submits a role. Authenticated browser sessions use an HttpOnly, SameSite=Lax cookie and expire after 12 hours. Set `SAARTHI_COOKIE_SECURE=1` when serving over HTTPS.

Older worker rows that had no password do not become password accounts automatically. They are kept in the database with their task history, while only the designated demo account is accessible through the demo action.

An administrator can preserve access for a known active worker profile from before sign-in by setting its password from the server environment with this command.

```bash
./.venv/bin/python scripts/set_worker_password.py --phone "9876500000"
```

### Prerequisites

- Python 3.10 or later
- pip
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Rupali2507/SAARTHI
cd SAARTHI
```

### 2. Create a Virtual Environment

```bash
python3 -m venv .venv
```

Activate it:

**Linux/macOS**

```bash
source .venv/bin/activate
```

**Windows**

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r api/requirements.txt
```

## Running the Backend

Start the FastAPI development server from the project root:

```bash
uvicorn api.app.main:app --reload
```

The backend will run at:

```text
http://127.0.0.1:8000
```

### API Documentation

FastAPI automatically generates interactive API documentation.

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### Health Check

```http
GET /health
```

Example response:

```json
{
  "status": "healthy"
}
```

### Version

```http
GET /version
```

Example response:

```json
{
  "version": "1.0.0"
}
```

## API Endpoints

### Worker Management

| Method | Endpoint | Description |
|---|---|---|
| POST | `/workers/` | Create a worker |
| GET | `/workers/` | Retrieve workers |
| PATCH | `/workers/{worker_id}` | Update worker details |
| DELETE | `/workers/{worker_id}` | Deactivate a worker |

### Task Pack Management

| Method | Endpoint | Description |
|---|---|---|
| POST | `/task-packs/load` | Load and register sample task packs |
| GET | `/task-packs/` | Retrieve active task packs |

### Task Session Management

| Method | Endpoint | Description |
|---|---|---|
| POST | `/task-sessions/` | Create a task session |
| GET | `/task-sessions/{session_id}` | Retrieve a task session |
| GET | `/task-sessions/worker/{worker_id}` | Retrieve sessions for a worker |

## Task Packs

Task packs define structured field workflows in JSON format.

Each task pack can contain:

- Pack identification and version.
- Task title.
- Execution steps.
- Required fields.
- Validation rules.
- Calculations.
- Escalation triggers.

Two sample task packs are currently included:

1. `sample_service_visit.json`
2. `sample_equipment_check.json`

### Loading Sample Task Packs

1. Start the backend.
2. Open Swagger UI at `http://127.0.0.1:8000/docs`.
3. Locate `POST /task-packs/load`.
4. Execute the endpoint.

The application reads the JSON files, validates their structure, and registers the task packs in the database.

To retrieve registered task packs, use:

```http
GET /task-packs/
```

## Database

SAARTHI currently uses SQLite for local development.

The database contains the following core entities:

| Table | Purpose |
|---|---|
| `worker` | Stores worker information |
| `taskpack` | Stores task pack definitions |
| `tasksession` | Tracks task execution sessions |
| `auditlog` | Stores task session activity records |

Database tables are created when the FastAPI application starts.

### Database Migrations

Alembic is configured for database schema versioning.

Check the current migration:

```bash
alembic current
```

Generate a migration after modifying database models:

```bash
alembic revision --autogenerate -m "describe your changes"
```

Apply migrations:

```bash
alembic upgrade head
```

## Running Tests

Run the backend test suite:

```bash
python -m pytest api/tests/ -v
```

The tests cover task pack loading, validation, and database registration.

## Code Quality

SAARTHI uses Ruff for linting and formatting.

Check for linting issues:

```bash
ruff check api/
```

Check formatting:

```bash
ruff format --check api/
```

Format the code:

```bash
ruff format api/
```

## Development Status

The project is being developed in phases.

The current backend implementation focuses on:

- Core API setup.
- Database models and configuration.
- Worker management.
- Task pack loading and validation.
- Task pack persistence.
- Task session management.
- Initial automated tests.
- Database migration setup.

Frontend integration and additional verification features are part of the ongoing development.

---

**SAARTHI — Making field operations structured, trackable, and verifiable.**
