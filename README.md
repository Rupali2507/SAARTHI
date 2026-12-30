# SAARTHI

**A voice-and-vision copilot that guides a field worker through a checklist and collects evidence for expert review.**

**Live:** <https://saarthi-copilot.duckdns.org/> (choose **Sign in → Continue with demo**)

Built for EY Techathon 7.0, Problem Statement 2: *AI for every worker*.

---

## The problem

Field workers complete checklist tasks while juggling speech, photos, forms and job notes, often in noisy places and in Hindi or Hinglish. Evidence goes missing, values get retyped, and the reviewer cannot tell where a number came from.

SAARTHI walks the worker through one step at a time, records what they say, type and photograph, links values to their evidence, shows what is missing, and keeps an auditable trail.

**SAARTHI does not make safety, medical, engineering, legal or financial decisions.** When asked for one, it says so and points the worker to a qualified reviewer.

## What it does

**For the worker**

- **Bring your own checklist.** Upload a PDF, Word file, text, Markdown, CSV or photo of a task list, or paste it. It becomes an ordered set of steps.
- **One step at a time,** with step order enforced and reasons required to skip optional steps.
- **Talk or type** in English, Hindi or Hinglish, with replies read aloud if wanted.
- **Photo evidence** with checks for blur, darkness, glare and duplicates. Location metadata is removed.
- **Documents:** text is read from PDFs and images (OCR in English and Hindi).
- **Accessibility:** large text, high contrast, large tap targets.

**For trust**

- Values are linked to the evidence they came from.
- Missing, unconfirmed and conflicting values are shown.
- A value heard by voice is read back and saved only after "yes".
- Every action is written to a hash-chained audit log that can be verified.

**For the reviewer**

- A read-only queue of all task sessions, with their evidence and audit logs.
- Latency and cost totals on the metrics page.

## How it works

```mermaid
flowchart LR
  U[Worker or reviewer browser] --> W[Next.js web app]
  W -->|/api proxy| A[FastAPI]
  A --> S[Service layer]
  S --> D[(SQLite)]
  S --> F[Audio, photos, documents]
  S --> STT[Speech to text<br/>faster-whisper or Groq Whisper]
  S --> V[OpenCV quality checks]
  S --> O[Tesseract and PyMuPDF]
  S --> L[LLM through Groq]
```

**Models assist; rules decide.** Step order, required photos, quality checks and number parsing are plain Python. The language model splits uploaded checklists into steps, rewords instructions, labels messages the rules cannot match and helps extract values. A step it reads from a checklist is kept only if its words appear in the uploaded file. If no model is configured, rule-based fallbacks and typing still work.

## Tech stack

| Layer | Technology |
|---|---|
| Web | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| API | Python 3.12, FastAPI, SQLModel, Alembic |
| Database | SQLite |
| Speech | faster-whisper (local), Groq Whisper (optional) |
| Vision and documents | OpenCV, Tesseract, PyMuPDF |
| Language model | Groq (optional) |
| Deployment | Docker Compose, Caddy |

## Run it locally

**You need:** Python 3.12, Node.js 22, ffmpeg, and Tesseract with English and Hindi data.

```bash
# Ubuntu / Debian
sudo apt-get install -y ffmpeg tesseract-ocr tesseract-ocr-hin
```

```bash
git clone https://github.com/Rupali2507/SAARTHI
cd SAARTHI

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r api/requirements.txt
cd web && npm install && cd ..

cp .env.example .env               # then edit it
alembic upgrade head
python -m api.app.seed             # demo account, sample packs, reviewer

make dev                           # API on :8000, web on :3000
```

Open <http://localhost:3000>. API documentation is at <http://localhost:8000/docs>.

## Configuration

| Variable | What it does | Default |
|---|---|---|
| `DATABASE_URL` | Database location | `sqlite:///./saarthi.db` |
| `UPLOAD_DIR` | Where evidence files are stored | `uploads` |
| `LLM_API_KEY` | Groq key. Leave unset to run without a language model | unset |
| `LLM_MODEL`, `LLM_BASE_URL` | Use another model or provider | built in |
| `STT_PROVIDER` | `groq` or `local` | `local` |
| `WHISPER_MODEL` | Local Whisper size | `small` |
| `VISION_PROVIDER` | `groq` turns on photo descriptions | off |
| `OCR_LANG` | For example `eng+hin` | `eng` |
| `REVIEWER_PHONE`, `REVIEWER_PASSWORD` | Reviewer account created by the seed step | unset |
| `SAARTHI_COOKIE_SECURE` | Set to `1` when serving over HTTPS | `0` |
| `API_PROXY_TARGET` | Where the web app forwards `/api` | `http://127.0.0.1:8000` |

Never commit `.env`.

## Deploy with Docker

Create `.env.server` with the variables above (including `SAARTHI_COOKIE_SECURE=1`), then:

```bash
SITE_ADDRESS=your-domain.example docker compose up -d --build
docker compose exec api python -m api.app.seed
```

Caddy obtains the HTTPS certificate and routes `/api` to the API.

## Accounts

| Role | How to get one | Can do |
|---|---|---|
| Demo worker | **Continue with demo** on the sign-in page | Run the sample task packs |
| Worker | **Create account** with phone and password | Upload a checklist and run it; sees only their own tasks |
| Reviewer | Created by the seed step, or by another reviewer | Read all task work; cannot change it |

Passwords are stored as scrypt hashes. Sessions use an HttpOnly cookie and expire after 12 hours.

## Task packs

A task pack is a JSON file in `packs/` that defines steps, fields, required photos and reference files. See [`packs/README.md`](packs/README.md). Two samples are included: an equipment condition check and a service visit.

## Testing and evaluation

```bash
python -m pytest api/tests -q      # 341 tests
ruff check . && ruff format --check .
cd web && npm run lint && npm run build
```

Early field-extraction evaluation (26 Dec 2026, 2 runs, a very small sample, so treat it as a smoke test rather than a benchmark):

| Approach | Text precision / recall | Number precision / recall | Invented values |
|---|---|---|---|
| Full pipeline (rules + model) | 67% / 67% | 100% / 100% | 0 |
| Model only (baseline) | 67% / 67% | 50% / 50% | 1 |

Details: [extraction evaluation](docs/extraction_eval.md) · [failure log](docs/failure_log.md)

## Status and limitations

| Requirement | Status |
|---|---|
| Guided checklist and workflow state | Done |
| Speech, photos, forms and documents | Done |
| Evidence linked to values | Done |
| Missing, blurred and conflicting evidence | Done |
| Audit trail | Done |
| Latency and cost reporting | Done |
| Supplied validation rules and calculations | **Not applied yet** |
| Expert escalation and reviewer decisions | **Partial:** judgement requests are refused and steps can be flagged; reviewers cannot approve or reject |
| Task-completion quality dossier | **Not built yet** |
| Speech accuracy report across noise and accents | **Not done yet** |

**Known issues**

- Sending a value before a step's required photo returns an error, but the value is still saved.
- Values outside a pack's validation range are accepted without a warning.
- Faces and house numbers are not blurred automatically.
- With hosted models switched on, messages, recordings and photos are sent to Groq.

## Documentation

- [Architecture](docs/architecture.md)
- [Model and data disclosure](DISCLOSURE.md)
- [Troubleshooting](docs/Troubleshooting.md)