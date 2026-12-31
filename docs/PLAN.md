# DataPilot: Plan and Status

_Last updated: 2026-12-30. Current position: Day 6 of 7 complete; Day 7 (deploy, verify, polish) is next._

This is the working plan: what was agreed, what has been built, and what is left. For *how* things work, see [architecture.md](architecture.md). For goals and the full feature list, see [prd.md](prd.md).

## 1. Goal

DataPilot is a domain-independent, AI-assisted data analysis tool, built as a **personal project showcase** that runs locally with one command. Users upload a file (CSV, TSV, Excel or JSON), and then either click **Auto-insights** or ask a question in plain English. They get an explanation, a table and a chart.

The LLM (Groq) only *plans*. Deterministic Pandas code validates and computes. Only the landing page is meant for public hosting (Vercel).

## 2. Agreed decisions

From the approved proposal and its amendments:

1. **Architecture:** a modular monolith (FastAPI) plus one Python worker. PostgreSQL is both the database and the job queue. No Kafka, Redis or Celery.
2. **Storage:** uploaded files live on a persistent Docker volume (`/data/datasets/<uuid>.csv`), with paths and metadata in PostgreSQL. No Parquet copy.
3. **LLM context is metadata only:** column names, types, missing and unique counts, and numeric/date ranges. Category labels are sent only if `SEND_SAMPLE_VALUES=true` (default off). Raw rows are never sent.
4. **Eight P0 operations:** `describe`, `filter` (with sort/limit), `aggregate`, `top_n`, `value_counts`, `correlation`, `missing_values`, `time_trend`. The P1 operations are duplicates, histogram, crosstab and outliers.
5. **Fenced job ownership:** each claim gets a new `lock_token`. Every worker write is conditioned on `id + lock_token + status='PROCESSING'`, so a stale worker cannot overwrite newer results. The result insert and the COMPLETED status are written in one transaction.
6. **Limits:** 5 MB upload, 200,000 rows, 100 columns, 20 datasets per user, 15 active jobs per user.
7. **Groq model:** `openai/gpt-oss-120b` with `json_schema` in strict mode, verified in Groq's docs on 2026-12-20. Strict mode needs a flat "wire" schema, which is converted into the real plan and re-validated. The model gets one repair call if its plan is invalid.

Decisions made during the build:

- **Input formats (Day 6):** CSV, TSV, Excel `.xlsx` and JSON/JSON Lines. Every upload is **normalised to CSV on upload** and only that CSV is stored, so nothing downstream changed. Excel uses the first visible sheet with data (no sheet picker). Column-type detection was deliberately left as it was.
- **No keyword "demo mode" (Day 6):** the offline planner with stored question patterns was removed. Instead:
  - **Auto-insights** (no AI, no key): up to six analyses chosen from the column types, with charts.
  - **Typed questions** need a Groq key. Without one, the API refuses them up front and the UI shows how to enable them.
- **Frontend:** React + Vite + TypeScript + Tailwind v4 + GSAP + Recharts, served by nginx (which also proxies `/api`). The design is light and minimal: an aurora/grid backdrop, glass surfaces and one indigo accent. Animations respect "reduce motion".
- **Dashboard (Day 6):** rebuilt so every part earns its place: an Ask bar, *Continue where you left off*, *Recent activity*, a conditional *Needs attention*, and a first-run checklist. Vanity counters and duplicate lists were removed.
- **Landing page:** a project showcase, not a sales page (demo video slot, animated architecture and pipeline section, setup guide), with two builds: local (with login) and Vercel (landing only).
- **Branding:** the product logo is in `frontend/public/` and used in the nav, sidebar, auth pages, footer and favicon.
- **Data semantics:**
  - Grouping and value counts merge values that differ only by case or surrounding spaces (`Sales` / `sales ` / `SALES`), shown under the most common spelling (found and fixed via the benchmark).
  - 0/1 columns are numeric, not boolean.
  - Text filters ignore case and whitespace.
  - A sum over a group with no values is **null**, not 0.
  - Empty calendar periods in a time trend are 0.
- **Ports:** Postgres on host port **5440**; the app on **3000** and the API on **8000** (all configurable).
- **Working agreements:** keep the code simple, keep the test suite small (under about 40 tests), and the owner makes all git commits and pushes.

## 3. Status by day

| Day | Scope | Status |
|---|---|---|
| 1 | Docker Compose (db, api, worker), config, Alembic schema, JWT auth, health/readiness | ✅ Done |
| 2 | Upload, validation and limits, dynamic profiler, preview, dataset CRUD, user isolation | ✅ Done |
| 3 | Plan schema, semantic validator, Pandas executor (8 operations), chart selection | ✅ Done |
| 4 | Postgres job queue and worker (atomic claim, fencing, retries, stale recovery), Groq planner with repair, jobs API | ✅ Done |
| 5 | Frontend foundation (auth, dashboard, datasets, profile, preview), showcase landing page, logo and branding | ✅ Done |
| 6 | Excel and JSON input, auto-insights, Analyze workspace (ask bar, live progress, charts, table, plan panel, retry), History and result pages, redesigned dashboard | ✅ Done |
| 7 | Vercel deployment, CI check on GitHub, typed questions against the live Groq API, security and edge-case pass, polish | ⏳ Next |

**Verified so far:**
- 39 backend tests pass (unit and integration, against real Postgres with real migrations).
- Both frontend builds compile.
- A real browser walkthrough in Docker, with no console errors: register, upload an Excel file and a JSON file, run auto-insights (six charts rendered), dashboard, history, a failed analysis with its error, and the mobile layout.

## 4. P0 scope checklist

- [x] Auth (JWT, bcrypt) and per-user data isolation
- [x] File upload (CSV, TSV, Excel, JSON), validation, profiling, preview and delete
- [x] 8 operations with validator and Pandas executor
- [x] Auto-insights (no key needed) and Groq typed questions (strict JSON schema, one repair call)
- [x] Postgres queue: atomic claim, fenced ownership, bounded retries with backoff, stale recovery, idempotent results
- [x] Chart selection in the backend, and charts rendered in the UI (bar, grouped bar, line, donut, histogram, scatter, heatmap)
- [x] Analyze workspace, History, per-result page, retry
- [x] Dashboard
- [x] Docker Compose one-command start, migrations, health checks, persistent volumes
- [x] Landing page: local version with login, and a Vercel landing-only build
- [x] README and docs
- [ ] CI confirmed green on GitHub (the workflow exists but has not run yet)
- [x] Typed questions confirmed against the live Groq API (6/6 completed on the free tier; see [benchmark.md](benchmark.md))
- [ ] Landing page deployed to Vercel (set the root directory to `frontend`) and demo video added

## 5. Next steps (Day 7)

- **Groq check:** done for aggregate questions (see [benchmark.md](benchmark.md)). Still worth trying a few filter and ranking questions by hand.
- **Deploy:** push, confirm the GitHub Actions run passes, deploy the landing build to Vercel, record the demo video and set `VITE_DEMO_VIDEO_URL`.
- **Hardening:** a security and edge-case pass (a real `JWT_SECRET`, huge or odd spreadsheets, empty datasets, error states).
- **Polish:** README screenshots and a final visual pass.

## 6. Known limitations and risks

- **Groq free tier:** typed questions work (verified, see [benchmark.md](benchmark.md)), but a burst of parallel questions exceeds the rate limit, and the app's retries are short (3 tries over about 20 s).
- **Auto-insights are a fixed set of analysis types.** They adapt to the data but are not free-form.
- **Excel:** only the first sheet with data is read, and only values (no formulas or macros).
- **No per-job timeout and no parse timeout.** Operations are bounded only by the size limits.
- **Type inference is heuristic.** Numeric-looking IDs are typed as numeric, and European decimal commas aren't parsed.
- **Out of scope for v1:** rate limiting, email verification, password reset and token revocation.

## 7. Later (P1 / P2)

- **P1:**
  - extra operations (duplicates, histogram, crosstab, outliers)
  - a sheet picker for Excel
  - CSV/PNG export
  - dark mode
  - a job events log
  - follow-up questions
  - a per-job timeout
- **P2:**
  - multi-file joins
  - more input formats
  - LISTEN/NOTIFY instead of polling
  - scheduled analyses
  - per-user rate limiting
  - object storage
