# DataPilot

**Upload a spreadsheet or JSON file, then ask questions in plain English or generate auto-insights, and get answers with tables and charts.**

DataPilot is a full-stack personal project. You upload a file from any domain (CSV, TSV, Excel or JSON), it profiles every column automatically, and you either click **Auto-insights** or ask something like *"average salary by department"*. For typed questions, an LLM (Groq) turns the question into a small, structured **analysis plan**. That plan is validated against your real columns and executed by deterministic **Pandas** code, never by the model. The right chart is chosen from the shape of the result.

> **Status:** the product works end to end. Remaining work is deployment, checking the Groq path against the live API, and final polish. See [docs/PLAN.md](docs/PLAN.md).

## Highlights

- **Works on any tabular data.** CSV, TSV, Excel (`.xlsx`) and JSON/JSON Lines are all converted to one canonical CSV on upload. There are no hardcoded column names or domain logic. The profiler detects numeric, categorical, boolean, datetime and text columns, and copes with formats like `$1,200`, `45%`, `(500)`, dd/mm dates and leading-zero IDs.
- **Two ways to analyse.**
  - **Auto-insights** need no AI at all. One click picks up to six analyses from the dataset's own column types (trend, average by group, distribution, breakdown, correlation, missing values, summary), each with a chart.
  - **Typed questions** use Groq and support filters, sorting and several metrics at once.
- **The AI plans, Pandas calculates.**
  - The LLM only produces a JSON plan from a fixed set of 8 operations.
  - No generated code or SQL is ever executed.
  - Every number comes from Pandas, so the same plan on the same data gives the same answer.
- **Private by default.** The LLM sees column names and summary statistics, never your rows.
- **Reliable background jobs.** PostgreSQL doubles as the job queue: workers claim jobs atomically, only the current owner can update a job, temporary failures retry with backoff, jobs left behind by a crashed worker are recovered, and results are stored exactly once.
- **Polished UI.**
  - A dashboard built around what you do next, an Analyze workspace with live progress, charts (bar, line, donut, histogram, scatter, correlation heatmap), a History page, and a project showcase landing page with an animated architecture diagram.
  - Built with React, TypeScript, Tailwind and GSAP, in a light, minimal theme that respects "reduce motion".

## How it works

```
Browser (React) ──► Frontend (nginx) ──/api──► API (FastAPI) ──► PostgreSQL (data + job queue)
                                                   │                    ▲
                                               CSV volume ◄──────── Worker (Python) ──► Groq (typed questions only)
```

1. **Upload:** the file is converted to CSV if needed, validated, stored on a Docker volume and profiled.
2. **Analyse:** *Auto-insights* queue several jobs that already carry their plan. A *typed question* queues one job.
3. **Claim:** a worker takes a job (`FOR UPDATE SKIP LOCKED`) and sends heartbeats while it works.
4. **Plan:** for a typed question, Groq turns the question and column metadata into a JSON plan using strict structured output.
5. **Validate:** column names, types and filter values are checked against the dataset. A wrong plan gets one automatic repair attempt.
6. **Compute:** Pandas executes the plan.
7. **Explain:** a chart type is chosen from the shape of the result and a plain-language summary is written.
8. **Deliver:** the result is stored once and shown in the app.

Full details are in [docs/architecture.md](docs/architecture.md). Goals and scope are in [docs/prd.md](docs/prd.md).

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, GSAP + ScrollTrigger, Recharts, served by nginx |
| API | Python 3.12, FastAPI, SQLAlchemy, Alembic, JWT (bcrypt) |
| Analysis | Pandas, NumPy, openpyxl (Excel) |
| AI | Groq API (`openai/gpt-oss-120b`, strict JSON schema) for typed questions |
| Database and queue | PostgreSQL 16 |
| Infrastructure | Docker Compose, GitHub Actions |

## Quick start

You need **Docker Desktop**. A free [Groq](https://console.groq.com) API key is needed only for typed questions.

```bash
git clone https://github.com/Abhinav-Marlingaplar/DataPilot.git
cd DataPilot
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

| URL | What |
|---|---|
| http://localhost:3000 | The app. The landing page has *Try the app* and *Log in*. |
| http://localhost:8000/docs | Interactive API documentation |
| http://localhost:8000/health, `/ready` | Liveness and readiness checks |

Database migrations run automatically on start, and data persists in Docker volumes between restarts.

### Using it

1. Create an account and **upload a file** (CSV, TSV, Excel or JSON, up to 5 MB). You land on the dataset page.
2. **Analyze tab:** click **Auto-insights** for an instant set of charts, or type a question and press **Ask** (needs a Groq key). Each result shows an explanation, a chart, a table and the exact plan that was run.
3. **Profile tab:** the detected type, missing values and statistics of every column. **Preview tab:** the rows.
4. **History:** every analysis you've run, with retry for failed ones. The **Dashboard** gives you a quick way back in.

### Configuration (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | *(empty)* | Needed for typed questions. Auto-insights work without it. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model id |
| `SEND_SAMPLE_VALUES` | `false` | Also send category labels (not just counts) to the LLM |
| `JWT_SECRET` | dev default | **Change this** for anything beyond local use. The app logs a warning while it is the default. |
| `MAX_UPLOAD_MB` / `MAX_ROWS` / `MAX_COLUMNS` | 5 / 200000 / 100 | Upload limits |
| `MAX_DATASETS_PER_USER` | 20 | Per-user dataset cap |
| `JOB_MAX_ATTEMPTS` / `JOB_STALE_SECONDS` | 3 / 60 | Retry limit and stale-job threshold |
| `WEB_HOST_PORT` / `API_HOST_PORT` / `DB_HOST_PORT` | 3000 / 8000 / 5440 | Host ports (change them if they clash) |

### Accepted files

| Format | Notes |
|---|---|
| `.csv`, `.tsv` | Delimiter (`, ; tab \|`) and encoding (UTF-8, Windows-1252, Latin-1) are detected. |
| `.xlsx` | The first sheet that has data is used. Values only (no macros). |
| `.json`, `.jsonl` | An array of objects (or an object wrapping one), or JSON Lines. Nested objects become dotted columns. |

Limits: 5 MB, 200,000 rows, 100 columns. A header row is required.

## Development

**Backend tests.** There are 39 focused tests. They run the real migrations against a separate test database in the Compose Postgres.

```bash
docker compose up -d db
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest                     # Windows: .venv\Scripts\python
```

**Frontend dev server.** Vite runs on port 5173 and proxies `/api` to localhost:8000.

```bash
cd frontend
npm install
npm run dev
```

## Landing page on Vercel

The same landing page serves two builds:

- **Local app (`npm run build`):** the landing page leads to login and the dashboard.
- **Public showcase (`npm run build:landing`):** landing page only, with *Watch the demo* and *View source* buttons. It has no login and makes no API calls.

To deploy, import the repo in Vercel and set the **root directory to `frontend`**. `frontend/vercel.json` already selects the landing build. Optional environment variables:

| Variable | Purpose |
|---|---|
| `VITE_DEMO_VIDEO_URL` | YouTube or Vimeo link, or a video file such as `/demo.mp4` placed in `frontend/public/`. Empty shows a "coming soon" poster. |
| `VITE_DEMO_VIDEO_POSTER` | Optional poster image for the video |
| `VITE_REPO_URL` | GitHub link used on the page |

## Project structure

```
DataPilot/
├─ docker-compose.yml   .env.example   .github/workflows/ci.yml
├─ backend/
│  ├─ app/       FastAPI app: routers, models, schemas, services (auth, datasets, jobs)
│  ├─ core/      analysis engine: convert, loader, profiler, plan, validator, executor, charts, insights
│  │  └─ llm/    Groq planner, explanations
│  ├─ worker/    job queue SQL, worker loop, per-job pipeline
│  ├─ alembic/   database migrations
│  └─ tests/     unit and integration tests, multi-domain fixtures
├─ frontend/
│  └─ src/       landing/ (showcase page), pages/ (app screens), components/, lib/
└─ docs/         architecture.md, prd.md, PLAN.md
```

## Roadmap

- [x] Day 1: Compose stack, schema and migrations, JWT auth, health checks
- [x] Day 2: file upload, validation, dynamic profiler, preview, dataset management
- [x] Day 3: plan schema, validator, Pandas executor, chart selection
- [x] Day 4: job queue and worker (fencing, retries, recovery), Groq planner, jobs API
- [x] Day 5: frontend foundation and the showcase landing page
- [x] Day 6: Excel and JSON input, auto-insights, Analyze workspace with charts, History, redesigned dashboard
- [ ] Day 7: Vercel deployment, CI check, testing typed questions against the live Groq API, final polish

Known limitations:
- The Groq integration has not yet been exercised against the live API.
- There is no per-job timeout.
- European decimal commas (`1,5`) are not parsed as numbers.
- Only the first sheet with data is read from an Excel workbook.
