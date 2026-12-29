# DataPilot

**Ask questions about any CSV in plain English and get answers with tables and charts.**

DataPilot is a full-stack personal project. You upload a CSV from any domain, it profiles every column automatically, and you ask questions such as *"average salary by department"* or *"monthly trend of sales"*. An LLM (Groq) turns each question into a small, structured **analysis plan**. That plan is validated against your real columns and executed by deterministic **Pandas** code, never by the model. The right chart is then chosen from the shape of the result.

> **Status:** the backend and the frontend foundation are complete, including the landing page. The in-app question box, the results view and job history are still to be built (Day 6 of 7). Until then, analyses can be run through the API. See [docs/PLAN.md](docs/PLAN.md).

## Highlights

- **Works on any tabular data.** There are no hardcoded column names or domain logic. The profiler detects numeric, categorical, boolean, datetime and text columns, and copes with formats like `$1,200`, `45%`, `(500)`, dd/mm dates and leading-zero IDs.
- **The AI plans, Pandas calculates.**
  - The LLM only produces a JSON plan from a fixed set of 8 operations: describe, filter, aggregate, top-N, value counts, correlation, missing values and time trend.
  - No generated code or SQL is ever executed.
  - Every number is computed by Pandas, so the same plan on the same data gives the same answer.
- **Private by default.** The LLM sees column names and summary statistics, never your rows. Without an API key, a built-in deterministic demo planner is used, so the app works fully offline.
- **Reliable background jobs.** PostgreSQL doubles as the job queue:
  - workers claim jobs atomically and only the current owner can update a job
  - temporary failures retry with exponential backoff
  - jobs left behind by a crashed worker are recovered
  - results are stored exactly once
- **Polished UI.**
  - The app is built with React, TypeScript, Tailwind and GSAP, in a light, minimal theme with animations that respect "reduce motion".
  - It includes a project showcase landing page with a demo video slot, an animated architecture diagram and a setup guide.

## How it works

```
Browser (React) ──► Frontend (nginx) ──/api──► API (FastAPI) ──► PostgreSQL (data + job queue)
                                                   │                    ▲
                                               CSV volume ◄──────── Worker (Python) ──► Groq (plan only)
```

1. **Upload:** the CSV is validated, stored on a Docker volume and profiled.
2. **Ask:** the question is saved as a `QUEUED` job.
3. **Claim:** a worker takes the job (`FOR UPDATE SKIP LOCKED`) and sends heartbeats while it works.
4. **Plan:** Groq turns the question and column metadata into a JSON plan using strict structured output. Without a key, the offline demo planner does this step.
5. **Validate:** column names, types and filter values are checked against the dataset. If the plan is wrong, the model gets one automatic repair attempt.
6. **Compute:** Pandas executes the plan.
7. **Explain:** a chart type is chosen from the shape of the result and a plain-language summary is written.
8. **Deliver:** the result is stored once and returned to the app.

Full details are in [docs/architecture.md](docs/architecture.md). Goals and scope are in [docs/prd.md](docs/prd.md).

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, GSAP + ScrollTrigger, served by nginx |
| API | Python 3.12, FastAPI, SQLAlchemy, Alembic, JWT (bcrypt) |
| Analysis | Pandas, NumPy |
| AI | Groq API (`openai/gpt-oss-120b`, strict JSON schema), plus an offline demo planner |
| Database and queue | PostgreSQL 16 |
| Infrastructure | Docker Compose, GitHub Actions |

## Quick start

You need **Docker Desktop**. A free [Groq](https://console.groq.com) API key is optional.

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

Database migrations run automatically on start. Data persists in Docker volumes between restarts.

### Configuration (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | *(empty)* | Empty means offline demo mode. Set it to use the LLM planner. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model id |
| `SEND_SAMPLE_VALUES` | `false` | Also send category labels (not just counts) to the LLM |
| `JWT_SECRET` | dev default | **Change this** for anything beyond local use. The app logs a warning while it is the default. |
| `MAX_UPLOAD_MB` / `MAX_ROWS` / `MAX_COLUMNS` | 5 / 200000 / 100 | Upload limits |
| `MAX_DATASETS_PER_USER` | 20 | Per-user dataset cap |
| `JOB_MAX_ATTEMPTS` / `JOB_STALE_SECONDS` | 3 / 60 | Retry limit and stale-job threshold |
| `WEB_HOST_PORT` / `API_HOST_PORT` / `DB_HOST_PORT` | 3000 / 8000 / 5440 | Host ports (change them if they clash) |

### Running an analysis today (API)

The question box arrives in the UI on Day 6. Until then, use the API docs at `/docs` or any HTTP client:

1. `POST /api/v1/auth/register` (or `/login`) returns an `access_token`. Send it as `Authorization: Bearer <token>`.
2. `POST /api/v1/datasets` with multipart field `file` uploads and profiles a CSV. You can also do this in the UI.
3. `POST /api/v1/jobs` with `{"dataset_id": "...", "question": "average sales by city"}` queues an analysis.
4. `GET /api/v1/jobs/{id}` shows the status. `GET /api/v1/jobs/{id}/result` returns the plan, explanation, table and chart spec.

## Development

**Backend tests.** There are 38 focused tests. They run the real migrations against a separate test database in the Compose Postgres.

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
│  ├─ core/      analysis engine: loader, profiler, plan, validator, executor, charts
│  │  └─ llm/    Groq planner, demo planner, explanations
│  ├─ worker/    job queue SQL, worker loop, per-job pipeline
│  ├─ alembic/   database migrations
│  └─ tests/     unit and integration tests, multi-domain CSV fixtures
├─ frontend/
│  └─ src/       landing/ (showcase page), pages/ (app screens), components/, lib/
└─ docs/         architecture.md, prd.md, PLAN.md
```

## Roadmap

- [x] Day 1: Compose stack, schema and migrations, JWT auth, health checks
- [x] Day 2: CSV upload, validation, dynamic profiler, preview, dataset management
- [x] Day 3: plan schema, validator, Pandas executor, chart selection
- [x] Day 4: job queue and worker (fencing, retries, recovery), Groq planner, demo planner, jobs API
- [x] Day 5: frontend foundation (auth, dashboard, datasets, profile, preview) and the showcase landing page
- [ ] Day 6: question box, live job status, results with charts (Recharts), job history
- [ ] Day 7: Vercel deployment, CI check, security and edge-case pass, final polish

Known limitations:
- The Groq integration has not yet been exercised against the live API.
- Demo mode does not understand filters.
- There is no per-job timeout.
- European decimal commas (`1,5`) are not parsed as numbers.
