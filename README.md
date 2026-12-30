# SAARTHI — Field Task Reality Check Copilot

<p align="center">
  <strong>VOICE · VISION · GUIDANCE</strong>
  <br/>
  <em>Field work, made clearer.</em>
  <br/><br/>
  A voice-and-vision copilot that guides frontline workers through real-world service tasks, captures supporting evidence, detects missing or conflicting information, and prepares an auditable record for expert review.
  <br/><br/>
  <!-- <a href="https://saarthi-copilot.duckdns.org/"><strong>Live Demo</strong></a> · -->
  <a href="https://github.com/Rupali2507/SAARTHI"><strong>Source Code</strong></a>
</p>

---

## Overview

Frontline workers often perform checklist-driven field tasks while dealing with photographs, documents, speech, job cards, and incomplete observations.

In noisy environments, important information can be missed, measurements can be incorrectly transcribed, and reviewers may struggle to verify where a reported value came from.

**SAARTHI** addresses this problem through an interactive, step-by-step fieldwork assistant.

Instead of acting as a generic chatbot, SAARTHI maintains task context, guides workers through an ordered checklist, collects multimodal evidence, verifies observations, and preserves an auditable history of the work performed.

It supports English, Hindi, and Hinglish interactions, making field workflows more accessible.

### The core principle

**Models assist. Rules decide. Evidence supports every claim.**

SAARTHI uses AI to assist with language understanding and information extraction, while deterministic Python logic controls workflow progression, required evidence, and quality checks.

---

## Live Application

**Try SAARTHI:** https://saarthi-copilot.duckdns.org/ (Disabled as of now. Will be live soon.)

1. Open the application.
2. Select **Sign in**.
3. Choose **Continue with demo**.
4. Explore the sample task packs and guided workflow.

---

## Key Features

### 1. Guided Checklist Execution

- Upload an existing checklist in PDF, Word, TXT, Markdown, CSV, or image format.
- Convert the checklist into an ordered sequence of actionable steps.
- Guide workers through one step at a time.
- Enforce step ordering.
- Require reasons when skipping optional steps.
- Maintain workflow state throughout the session.

### 2. Voice-Enabled Interaction

- Supports English, Hindi, and Hinglish.
- Accepts spoken or typed observations.
- Supports local speech recognition using faster-whisper.
- Optionally supports Groq Whisper.
- Provides text-to-speech responses.
- Reads back voice-extracted values and saves them only after worker confirmation.

### 3. Multimodal Evidence Collection

Workers can provide evidence through:

- Photographs of equipment, labels, gauges, and other field objects.
- Uploaded PDF documents.
- Images containing written information.
- Spoken observations.
- Typed notes.

Document processing includes:

- PDF text extraction using PyMuPDF.
- OCR using Tesseract.
- English and Hindi OCR support.

### 4. Image Quality Verification

SAARTHI uses OpenCV-based checks to identify potential evidence-quality problems, including:

- Blurred photographs.
- Dark images.
- Glare.
- Duplicate images.

Unusable evidence can be identified rather than silently treated as valid.

Location metadata is removed from uploaded photographs.

### 5. Evidence-Linked Information Extraction

Every important extracted value should be traceable to its supporting evidence.

SAARTHI:

- Extracts relevant information from worker observations and uploaded documents.
- Associates extracted values with their source evidence.
- Identifies missing and unconfirmed information.
- Highlights conflicting observations.
- Requests confirmation before accepting voice-extracted values.

### 6. Reviewer Dashboard

A separate reviewer interface provides:

- A read-only queue of task sessions.
- Access to submitted evidence.
- Visibility into task activity and audit history.
- Access to operational metrics.

Reviewers can inspect the recorded work without silently modifying the worker's original observations.

### 7. Auditable Workflow

Every important action is recorded in a hash-chained audit log.

This provides:

- Traceability of task activities.
- A history of recorded observations.
- Evidence of workflow progression.
- A mechanism for verifying audit-log integrity.

### 8. Accessibility

The interface includes:

- Large text options.
- High-contrast presentation.
- Large interactive touch targets.
- Voice-assisted interaction.

---

## How SAARTHI Works

```mermaid
flowchart TD
    A[Worker uploads checklist] --> B[Checklist Processing]
    B --> C[Ordered Task Steps]
    C --> D[Guided Worker Interaction]

    D --> E[Voice / Text Input]
    D --> F[Photo Evidence]
    D --> G[Documents]

    E --> H[Speech Recognition]
    F --> I[Image Quality Checks]
    G --> J[OCR / PDF Extraction]

    H --> K[Information Extraction]
    I --> K
    J --> K

    K --> L[Evidence Association]
    L --> M[Deterministic Validation]
    M --> N[Workflow State Update]
    N --> O[Audit Log]

    O --> P[Reviewer Dashboard]
    P --> Q[Expert Review]
```

### AI-Assisted, Rule-Governed Architecture

SAARTHI separates probabilistic AI operations from deterministic workflow decisions.

| Component | Responsibility |
|---|---|
| Language model | Checklist interpretation, instruction rewording, and assisted information extraction |
| Python rules | Step ordering, required photographs, quality checks, and number parsing |
| Speech recognition | Converting spoken observations into text |
| OpenCV | Photograph quality assessment |
| Tesseract | Extracting text from images |
| PyMuPDF | Extracting information from PDFs |
| Audit system | Maintaining a verifiable history of task actions |

If an AI model is unavailable, typing and rule-based fallbacks remain available for supported workflows.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript |
| Styling | Tailwind CSS 4 |
| Backend | Python 3.12, FastAPI |
| Database | SQLite, SQLModel |
| Database Migrations | Alembic |
| Speech Recognition | faster-whisper, Groq Whisper |
| Computer Vision | OpenCV |
| OCR | Tesseract |
| PDF Processing | PyMuPDF |
| Language Model | Groq (optional) |
| Deployment | Docker Compose, Caddy |
| Testing | Pytest, Ruff |
| Version Control | Git, GitHub |

---

## Project Structure

```text
SAARTHI/
│
├── api/
│   ├── app/
│   │   ├── models/
│   │   ├── services/
│   │   ├── routes/
│   │   └── ...
│   ├── tests/
│   └── requirements.txt
│
├── web/
│   ├── app/
│   ├── components/
│   ├── public/
│   └── package.json
│
├── packs/
│   ├── sample_equipment_check.json
│   ├── sample_service_visit.json
│   └── README.md
│
├── docs/
│   ├── architecture.md
│   ├── failure_log.md
│   └── ...
│
├── eval/
├── scripts/
├── test_images/
│
├── .github/
│   └── workflows/
│
├── docker-compose.yml
├── api.Dockerfile
├── web.Dockerfile
├── Caddyfile
├── alembic.ini
├── Makefile
├── pyproject.toml
├── .env.example
├── DISCLOSURE.md
└── README.md
```

---

## Getting Started

### Prerequisites

Install the following:

- Python 3.12
- Node.js 22
- npm
- FFmpeg
- Tesseract OCR with English and Hindi language data

For Ubuntu/Debian:

```bash
sudo apt-get update

sudo apt-get install -y \
    ffmpeg \
    tesseract-ocr \
    tesseract-ocr-hin
```

### 1. Clone the Repository

```bash
git clone https://github.com/Rupali2507/SAARTHI.git

cd SAARTHI
```

### 2. Set Up Python Environment

```bash
python3 -m venv .venv

source .venv/bin/activate

pip install -r api/requirements.txt
```

### 3. Install Frontend Dependencies

```bash
cd web

npm install

cd ..
```

### 4. Configure Environment Variables

```bash
cp .env.example .env
```

Configure the required variables in `.env`.

For example:

```env
DATABASE_URL=sqlite:///./saarthi.db

UPLOAD_DIR=uploads

LLM_API_KEY=
STT_PROVIDER=local

WHISPER_MODEL=small

OCR_LANG=eng+hin

SAARTHI_COOKIE_SECURE=0
```

The language model is optional. Without a configured model, SAARTHI can use supported rule-based fallbacks and typed interaction.

**Never commit API keys, passwords, or production environment files.**

### 5. Initialize the Database

```bash
alembic upgrade head
```

### 6. Seed Demo Data

```bash
python -m api.app.seed
```

This initializes the demo account, sample task packs, and reviewer account.

### 7. Start the Application

```bash
make dev
```

The application will be available at:

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |

---

## Docker Deployment

SAARTHI supports containerized deployment using Docker Compose and Caddy.

Create a `.env.server` file with the required production configuration.

Ensure HTTPS is enabled:

```env
SAARTHI_COOKIE_SECURE=1
```

Then run:

```bash
SITE_ADDRESS=your-domain.example \
docker compose up -d --build
```

Initialize demo data:

```bash
docker compose exec api python -m api.app.seed
```

Caddy handles HTTPS certificate provisioning and routes API requests to the backend.

---

## Testing and Evaluation

SAARTHI includes automated backend tests and frontend quality checks.

### Run Backend Tests

```bash
python -m pytest api/tests -q
```

The repository's documented test count is **341 tests**.

### Run Code Quality Checks

```bash
ruff check .
ruff format --check .
```

### Run Frontend Checks

```bash
cd web

npm run lint

npm run build
```

### Early Information Extraction Evaluation

An initial smoke test was conducted on 26 December 2026.

| Approach | Text Precision | Text Recall | Number Precision | Number Recall | Invented Values |
|---|---:|---:|---:|---:|---:|
| Full pipeline (rules + model) | 67% | 67% | 100% | 100% | 0 |
| Model-only baseline | 67% | 67% | 50% | 50% | 1 |

**Important:** This evaluation used only two runs and a very small sample. These results are preliminary and should not be interpreted as statistically reliable benchmark performance.

---

## Current Implementation Status

| Capability | Status |
|---|---|
| Guided checklist execution | Implemented |
| Workflow-state tracking | Implemented |
| Voice, text, photo, and document inputs | Implemented |
| English, Hindi, and Hinglish interaction | Implemented |
| Evidence association with extracted values | Implemented |
| Missing and unconfirmed information detection | Implemented |
| Image quality checks | Implemented |
| Contradictory evidence visibility | Implemented |
| Hash-chained audit trail | Implemented |
| Latency and cost reporting | Implemented |
| Supplied validation rules and calculations | Pending |
| Expert escalation and reviewer decisions | Partially implemented |
| Complete task-completion quality dossier | Pending |
| Comprehensive speech accuracy evaluation | Pending |

---

## Safety, Trust and Limitations

SAARTHI is designed as a fieldwork guidance and evidence-collection assistant, not an autonomous decision-making system.

It does not make professional:

- Safety decisions.
- Medical decisions.
- Engineering decisions.
- Legal decisions.
- Financial decisions.

Requests that require professional judgment are refused or directed to qualified reviewers.

### Known Limitations

- Values outside a task pack's validation range are not yet consistently flagged.
- Some workflow validation rules and calculations are not yet implemented.
- Reviewer approval and rejection workflows are not yet available.
- Faces and house numbers are not automatically blurred.
- Some evidence-ordering errors can still result in a value being saved.
- Speech accuracy requires more extensive testing across accents, background noise, and language switching.

### Data and Model Disclosure

When hosted AI services are enabled, messages, recordings, and photographs may be transmitted to Groq for processing.

See [DISCLOSURE.md](DISCLOSURE.md) for further information.

---

## Why SAARTHI?

Traditional checklist applications primarily record whether a task was completed.

SAARTHI focuses on a more important question:

**Can the completed task be understood, verified, and reviewed using the evidence collected in the field?**

By combining guided workflows, voice interaction, computer vision, document processing, deterministic checks, and auditability, SAARTHI aims to make frontline work more structured and reviewable.

---

## Built For

**EY Techathon 7.0 — Problem Statement 2**

**Challenge II: AI for Every Worker**

Building a voice-and-vision copilot that helps frontline workers complete defined service tasks and prepare review-ready records.

---

## Author

**Rupali Kumari**

- GitHub: [@Rupali2507](https://github.com/Rupali2507)
- Project: [SAARTHI](https://github.com/Rupali2507/SAARTHI)
- Live Demo: [saarthi-copilot.duckdns.org](https://saarthi-copilot.duckdns.org/)

---

<p align="center">
  <strong>SAARTHI — Making every field task clearer, more traceable, and easier to review.</strong>
</p>
