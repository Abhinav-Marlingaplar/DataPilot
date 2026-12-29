# DataPilot: Plan and Status

_Last updated: 2026-12-29. Current position: Day 5 of 7 complete; Day 6 is next._

This is the working plan: what was agreed, what has been built, and what is left. For *how* things work, see [architecture.md](architecture.md). For goals and the full feature list, see [prd.md](prd.md).

## 1. Goal

DataPilot is a domain-independent, AI-assisted data analysis tool, built as a **personal project showcase** that runs locally with one command. Users upload a CSV, ask questions in plain English and get answers as an explanation, a table and a chart.

The LLM (Groq) only *plans*. Deterministic Pandas code validates and computes. Only the landing page is meant for public hosting (Vercel).

## 2. Agreed decisions

From the approved proposal and its amendments:

1. **Architecture:** a modular monolith (FastAPI) plus one Python worker. PostgreSQL is both the database and the job queue. No Kafka, Redis or Celery.
2. **Storage:** uploaded CSVs live on a persistent Docker volume (`/data/datasets/<uuid>.csv`), with paths and metadata in PostgreSQL. No Parquet copy.
3. **LLM context is metadata only:** column names, types, missing and unique counts, and numeric/date ranges. Category labels are sent only if `SEND_SAMPLE_VALUES=true` (default off). Raw rows are never sent.
4. **Eight P0 operations:** `describe`, `filter` (with sort/limit), `aggregate`, `top_n`, `value_counts`, `correlation`, `missing_values`, `time_trend`. The P1 operations are duplicates, histogram, crosstab and outliers.
5. **Fenced job ownership:** each claim gets a new `lock_token`. Every worker write is conditioned on `id + lock_token + status='PROCESSING'`, so a stale worker cannot overwrite newer results. The result insert and the COMPLETED status are written in one transaction.
6. **Synchronous profiling with limits:** 5 MB, 200,000 rows, 100 columns, 20 datasets per user, 5 active jobs per user.
7. **Groq model:** `openai/gpt-oss-120b` with `json_schema` in strict mode.
   - It was verified in Groq's docs on 2026-12-20. `llama-3.3-70b-versatile` is deprecated.
   - Strict mode requires a flat "wire" schema, which is converted into the real plan and re-validated.
   - The model gets one repair call if the plan is invalid.
8. **Demo mode is deterministic:** keyword rules plus column-name matching, with no network and no randomness.

Decisions made during the build:

- **Python and pins:** Python 3.12 in containers. Pandas is pinned `<3` and SQLAlchemy `<2.1` for predictability.
- **Ports:** Postgres is exposed on host port **5440** (5433 was taken on the dev machine). The app runs on **3000** and the API on **8000**, all configurable in `.env`.
- **Data semantics:**
  - 0/1 columns are numeric, not boolean.
  - Text filters ignore case and whitespace.
  - A sum over a group with no values is **null**, not 0.
  - Empty calendar periods in a time trend are 0.
- **Explanations** use fixed templates. There is no second LLM call.
- **Frontend:**
  - React + Vite + TypeScript + Tailwind v4 + GSAP, served by nginx, which also proxies `/api`.
  - The design is light and minimal: an aurora/grid backdrop, glass surfaces and one indigo accent. Animations respect "reduce motion".
- **Branding:** the product logo (paper-plane over rising bars, with a "DataPilot" wordmark) is in `frontend/public/` and replaces the earlier placeholder mark everywhere (nav, sidebar, auth pages, footer, favicon).
- **One landing page, two builds:** the local app (landing page, then login) and a Vercel landing-only build (`npm run build:landing`). The landing page is a **project showcase**, not a sales page:
  - demo video slot (`VITE_DEMO_VIDEO_URL`)
  - an animated architecture and pipeline section
  - a setup guide
- **Working agreements:**
  - Keep the code simple.
  - Keep the test suite small (under about 40 tests).
  - The owner reviews and makes all git commits and pushes.

## 3. Status by day

| Day | Scope | Status |
|---|---|---|
| 1 | Docker Compose (db, api, worker), config, Alembic schema, JWT auth, health/readiness | ✅ Done |
| 2 | CSV upload, validation and limits, dynamic profiler, preview, dataset CRUD, user isolation | ✅ Done |
| 3 | Plan schema, semantic validator, Pandas executor (8 operations), deterministic chart selection | ✅ Done |
| 4 | Postgres job queue and worker (atomic claim, fencing, retries with backoff, stale recovery), Groq planner with repair, demo planner, jobs API | ✅ Done |
| 5 | Frontend foundation: auth, dashboard, dataset manager, upload, profile and preview. Showcase landing page with GSAP animations, demo video slot, architecture diagram, pipeline and setup guide. Frontend container in Compose. | ✅ Done |
| 6 | Analysis workspace: question box, live job status, results (explanation, table, chart), job history with retry | ⏳ Next |
| 7 | Vercel deployment of the landing build, CI check on GitHub, security and edge-case pass, polish, buffer | ⏳ Pending |

**Verified so far:**
- 38 backend tests pass (unit and integration, against real Postgres with real migrations).
- Both frontend builds compile.
- End-to-end runs in Docker work: upload, then a queued job, then the worker, then a result with chart and explanation.
- A headless-browser walkthrough of the landing page and the app showed no console errors, on desktop and mobile.

## 4. P0 scope checklist

- [x] Auth (JWT, bcrypt) and per-user data isolation
- [x] CSV upload, validation, profiling, preview and delete
- [x] 8 operations with validator and Pandas executor
- [x] Groq planner (strict JSON schema, one repair call)
- [x] Deterministic demo mode
- [x] Postgres queue: atomic claim, fenced ownership, bounded retries with backoff, stale recovery, idempotent results
- [x] Chart selection (bar, grouped bar, line, pie, histogram, scatter, heatmap): the backend produces the chart spec
- [x] Docker Compose one-command start, migrations, health checks, persistent volumes
- [x] Landing page: local version with login, and a Vercel landing-only build
- [x] README and docs (`architecture.md`, `prd.md`, this file)
- [ ] **Question box and results view with charts in the UI** (Day 6)
- [ ] **Job history UI with retry** (Day 6)
- [ ] CI confirmed green on GitHub (Day 7; the workflow exists but has not run yet)
- [ ] Landing page deployed to Vercel (Day 7; set the root directory to `frontend`)

## 5. Next steps

**Day 6: analysis workspace**
- Add Recharts.
- On the dataset page, add a question box with example questions generated from the column types. Submitting it calls `POST /jobs`.
- Poll `GET /jobs/{id}` every 1–2 s, showing queued, processing and done states clearly.
- Results view:
  - the explanation
  - the table, with a "showing first N rows" note when results are truncated
  - the chart rendered from the backend chart spec (`bar`, `line`, `pie`, `histogram`, `scatter`, `heatmap`; contract in architecture.md section 4.6)
  - an optional "show plan" panel
- Show failed and unsupported answers with their reason and a retry button.
- Add a job history page (`/app/jobs`) and a nav link, and point the dashboard's recent analyses at it.

**Day 7: finish**
- Deploy the landing build to Vercel and add the demo video URL once it is recorded.
- Push and confirm the GitHub Actions run passes.
- Try a few real questions with a Groq key, including filters and an unanswerable one, and adjust the wire schema if Groq rejects it.
- Do a security and edge-case pass: a real `JWT_SECRET` note, error states, large files, empty datasets.
- Final README pass with screenshots.

## 6. Known limitations and risks

- **Groq has not been tested live.** It has only been tested with a fake client. If the API rejects the schema, jobs fail cleanly with `llm_error`.
- **Demo mode is narrow.** It cannot filter, and says so when it can't map a question.
- **No per-job timeout and no parse timeout.** Operations are bounded only by the size limits.
- **Type inference is heuristic.** Numeric-looking IDs are typed as numeric, and European decimal commas aren't parsed.
- **Out of scope for v1:** rate limiting, email verification, password reset and token revocation.

## 7. Later (P1 / P2)

- **P1:**
  - suggested questions
  - extra operations (duplicates, histogram, crosstab, outliers)
  - CSV/PNG export
  - a plan transparency panel
  - dark mode
  - a job events log
  - follow-up questions
  - a per-job timeout
- **P2:**
  - multi-file joins
  - Excel/JSON ingestion
  - LISTEN/NOTIFY instead of polling
  - scheduled analyses
  - per-user rate limiting
  - object storage
