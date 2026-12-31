# DataPilot: Architecture

Audience: engineers (or a new AI session) picking the project up. Read [prd.md](prd.md) first for *what* and *why*; this document is *how*. It describes the code as of the end of Day 4. The original plan and its approved amendments are in [PLAN.md](PLAN.md).

## 1. Overview

A **modular monolith plus one worker process**, with PostgreSQL as the only infrastructure (database *and* job queue).

```
                     ┌────────────────────────── Docker Compose ───────────────────────────┐
 Browser ──HTTP──►   │  api (FastAPI)  ──────────┐                                          │
 (frontend: Day 5)   │   auth, datasets, jobs    │ SQL                                      │
                     │                           ▼                                          │
                     │                     ┌───────────┐   claim / heartbeat / complete     │
                     │                     │ PostgreSQL│◄───────────────────────────┐       │
                     │                     └───────────┘                            │       │
                     │  /data volume (uploaded CSVs) ◄── read by api + worker       │       │
                     │                                                        worker (Python)│
                     │                                                         │             │
                     │                                    plan ◄── Groq API ◄──┤ (typed questions only)
                     │                                    validate ► Pandas execute ► chart spec
                     └──────────────────────────────────────────────────────────────────────┘
```

Containers today: `db` (Postgres 16), `api`, `worker` (same image as `api`, different command). A `frontend` container is added on Day 5.

**Key principle.** The LLM never executes anything. Its only output is a *plan* (data). Everything downstream is deterministic code that validates the plan against the real dataset schema and runs Pandas. See section 6.

## 2. Repository layout

```
DataPilot/
├─ docker-compose.yml  .env.example  README.md  .github/workflows/ci.yml
├─ docker/db-init/01-test-db.sql          creates the datapilot_test database on first DB start
├─ docs/                                  prd.md, architecture.md, PLAN.md
└─ backend/
   ├─ Dockerfile  requirements.txt  alembic.ini  pytest.ini
   ├─ alembic/versions/                   0001 initial schema, 0002 datasets.profile
   ├─ app/                                the web API (imports core/)
   │  ├─ main.py config.py db.py security.py deps.py errors.py
   │  ├─ api/        auth.py datasets.py jobs.py health.py        (routers)
   │  ├─ models/     tables.py (SQLAlchemy)                        schemas/ (Pydantic I/O models)
   │  └─ services/   datasets.py (upload/profile/run_analysis)  storage.py (files on the volume)
   ├─ core/                               pure analysis engine; no web or DB imports
   │  ├─ loader.py profiler.py            CSV -> typed DataFrame + statistics
   │  ├─ schema.py plan.py validator.py   plan format + semantic checks
   │  ├─ executor.py charts.py runner.py  Pandas execution, chart choice, one-call pipeline
   │  └─ llm/   groq_planner.py explain.py errors.py
   ├─ worker/    main.py (loop) jobs.py (queue SQL) pipeline.py (one job)
   └─ tests/     unit/ integration/ fixtures.py conftest.py
```

Dependency direction: `app/` and `worker/` import `core/`; `core/` imports neither. The worker imports a few `app/` pieces (settings, DB session, models, dataset service).

## 3. Data model (PostgreSQL; migrations in `backend/alembic/versions`)

| Table | Purpose and key columns |
|---|---|
| `users` | `id` uuid, `email` unique (stored lowercase), `password_hash` (bcrypt) |
| `datasets` | `user_id` FK, `name`, `original_filename`, `file_path` (relative to `DATA_DIR`, server-generated `datasets/<uuid>.csv`), `size_bytes`, `row_count`, `col_count`, `profile` JSONB (`encoding`, `delimiter`, `duplicate_rows`, `missing_cells`) |
| `dataset_columns` | `dataset_id` FK, `name`, `position`, `inferred_type`, `null_count`, `unique_count`, `stats` JSONB. Stats depend on type (see 4.2). For datetimes `stats.dayfirst` records the detected day/month order so typing is replayed identically at execution. |
| `analysis_jobs` | `user_id`, `dataset_id`, `question`, `status`, `attempts`, `max_attempts`, `run_after`, `locked_by`, **`lock_token`**, `heartbeat_at`, `last_error`, `error_code`, `mode` (`llm` for typed questions, `insight` for auto-insights), **`preset_plan`** JSONB (auto-insights carry their plan; no LLM call), timestamps. CHECK constraint on status. Index `(status, run_after)` for claiming. |
| `analysis_results` | **`job_id` UNIQUE** FK, `plan` JSONB, `result` JSONB (`kind`, `table`, `stats`, `chart`), `explanation`, `model`, `tokens_in/out`, `duration_ms` |

All foreign keys cascade on delete, so deleting a dataset removes its jobs and results; deleting a user removes everything. Uploaded files live on the `appdata` Docker volume, **not** in the database; only their relative path is stored.

## 4. The analysis engine (`backend/core/`)

### 4.1 Loading (`loader.py`)
Everything is read **as strings** first (`dtype=str`) so nothing is silently reinterpreted (e.g. `02134` keeps its zero). Steps: reject empty or binary (NUL bytes) input; decode (UTF-8/BOM, then cp1252, then latin-1); sniff the delimiter from the first lines; read with `header=None` and take the first row as the header so names are controlled: blank names become `column_N`, duplicates become `name_2`, case-insensitively unique, max 255 chars; strip whitespace; turn NA tokens (`""`, `NA`, `N/A`, `null`, `none`, `nan`, `-`, `?`...) into missing; enforce row and column limits. Ragged rows raise `malformed_csv`. The **same function** is used at upload and at execution, so column names are identical in both places.

### 4.1b Accepted formats (`core/convert.py`)
Every upload is normalised to **CSV bytes** before anything else happens, so the loader, profiler, executor and storage only ever deal with CSV. CSV and TSV pass through untouched.
- **Excel `.xlsx`:** the first visible sheet that has data is used (its name is recorded in the dataset profile). Values only (formulas use their last saved result); blank rows are skipped; the first row is the header. Dates become ISO dates, whole numbers lose the `.0`, booleans become true/false. `.xlsm`/`.xls` are rejected. The file is a zip, so the total unzipped size is capped (60 MB) against zip bombs, and rows/columns are capped while reading.
- **JSON `.json` / `.jsonl`:** an array of objects, an object wrapping one such array, or JSON Lines. Nested objects are flattened into dotted columns (`address.city`, two levels deep); arrays inside a cell are kept as JSON text. A plain array of values becomes a single `value` column.
- Only the converted CSV is stored (`datasets/<uuid>.csv`); `original_filename` keeps the uploaded name for display, and `profile.source_format` / `profile.sheet` record where it came from. The 5 MB, 200,000-row and 100-column limits apply to the upload and to the converted data.

### 4.2 Profiling (`profiler.py`)
Type inference per column, on non-null values, in this order:
1. **boolean**: every value in {true,false,yes,no,t,f,y,n} (case-insensitive). 0/1 columns are *numeric* on purpose.
2. **numeric**: at least 95% parse after cleaning currency symbols, thousands separators, trailing `%`, and accounting negatives `(500)`. Values with leading zeros (`007`) are *not* numbers. Unparseable leftovers are counted as `invalid_count`.
3. **datetime**: at least 95% match a date pattern and parse. Day-first vs month-first is detected from the data (`dayfirst`, plus `ambiguous_day_month` when it cannot be known). Timezone-aware values are converted to naive UTC.
4. **categorical**: at most 20 distinct values, or at most 100 distinct and at most 20% of rows, and average length at most 50.
5. otherwise **text**.

Stats by type: numeric (min, max, mean, median, std, q25, q75, zeros, negatives, integer_like, invalid_count); boolean (true/false counts); datetime (min, max, span_days, dayfirst); categorical (top 10 values with counts); text (avg/max length, examples). `null_count` always means truly-missing cells. `apply_types(df, specs)` converts a raw string frame to typed columns and is what the executor uses.

### 4.3 The plan (`plan.py`)
A plan is JSON with an `operation` and parameters (Pydantic discriminated union, unknown fields forbidden, bounds enforced). Every plan may carry up to 5 `filters`.

| Operation | Parameters | Output table |
|---|---|---|
| `describe` | `columns?` | one row per column: type, count, missing, unique, stats |
| `filter` | `columns?`, `sort[]`, `limit` (default 100) | matching rows |
| `aggregate` | `group_by[]` (0-3), `metrics[]` (1-5), `sort?`, `limit` | group keys + one column per metric |
| `top_n` | `group_by?`, `metric`, `n` (1-100), `ascending`, `columns?` | ranked groups, or (no `group_by`) ranked rows |
| `value_counts` | `column`, `n` | value, count, percent. Numeric columns with >20 distinct values are binned. |
| `correlation` | `columns?` (numeric, >=2), `method` | correlation matrix |
| `missing_values` | `columns?` | missing count and percent per column |
| `time_trend` | `date_column`, `frequency` D/W/M/Q/Y, `metric` | one row per period |

A *metric* is `{func: sum|mean|median|min|max|count|nunique, column?}`; `column` may be null only for `count` (row count). Output column names are deterministic: `count`, or `func(column)` such as `sum(units)`. Sorting an aggregate refers to these names.

### 4.4 Validation (`validator.py`)
Runs against the dataset's actual columns and returns a **canonical copy** of the plan, or raises `PlanValidationError` with **all** issues (`path`, `code`, `message`). Those issues are exactly what the LLM repair call receives.
- **Name resolution:** exact match first, then trimmed, case-insensitive, then punctuation-insensitive; ambiguous matches are rejected. Unknown names get "did you mean ..." suggestions and the available column list.
- **Type rules:** sum/mean/median need numeric; min/max need numeric or datetime; grouping by datetime is rejected (use `time_trend`); `time_trend` needs a datetime column; correlation needs numeric columns; `>`/`<`/`between` need numeric or datetime; `contains` needs categorical or text.
- **Value coercion:** filter values are converted to the column's type (`"$1,200"` to 1200, `"Yes"` to true, dates to ISO). A `between` with swapped bounds is reordered.

### 4.5 Execution (`executor.py`)
Pure Pandas/NumPy over the typed frame. **No `eval`, `query`, SQL or string-built code**; column names are only ever used as keys. Semantics worth knowing:
- Text comparisons (`==`, `in`, `contains`...) are **case- and whitespace-insensitive**; `contains` is a literal substring, not a regex.
- Grouping (`aggregate`, `top_n` by group) and `value_counts` on categorical/text columns merge spellings that differ only by case or surrounding whitespace, and label each group with its most common spelling.
- `!=` and `not_in` exclude missing values (SQL-like).
- A `sum` over a group whose values are all missing is **null**, not 0. In a time trend, periods with *no rows at all* are 0 for sum/count and null for mean/min/max.
- Result tables are capped at 1,000 rows (`truncated` and `total_rows` say so). A time trend over more than 1,000 periods errors with a hint to use a coarser frequency. Scatter data is capped at 500 points.
- All values are converted to JSON-safe types (NaN/inf become null). Ties in rankings are broken alphabetically for determinism.
- Errors that are about the data (no rows left, too few rows to correlate) raise `ExecutionError` with a code.

### 4.6 Charts (`charts.py`)
Chosen from the plan and the result, never by the LLM. Returned as `{type, title, x, y: [keys], data: [records], x_label, y_label, horizontal, truncated}`, or `null` when a table is the right output.

| Result | Chart |
|---|---|
| aggregate / top_n with 1 group column | bar (up to 4 metrics as series) |
| aggregate with 2 group columns, 1 metric | grouped bar (pivoted wide); falls back to a combined-label bar if too many categories |
| time_trend | line |
| value_counts, binned numeric | histogram |
| value_counts, <=8 categories of a categorical/boolean column (at least 2) | pie, otherwise bar of the top values |
| correlation of exactly 2 columns | scatter (data keys are `x` and `y`; labels hold column names) |
| correlation of more columns | heatmap (`data` = `{x, y, value}`, plus `categories`) |
| missing_values (only if something is missing) | horizontal bar of percent missing |
| describe, filter, ungrouped aggregate, row-mode top_n | none |

Charts are capped at 50 bar categories and 500 line points; the table always keeps the full result.

### 4.7 One call: `runner.run_plan`
`run_plan(raw_df, columns, plan_dict)` = parse, validate, type, execute, chart. Returns `{plan (canonical), kind, table, stats, chart}`. `app.services.datasets.run_analysis(dataset, plan)` wraps it for a stored dataset.

## 5. AI workflow (`backend/core/llm/`)

The same plan format comes from either planner.

**Groq planner (`groq_planner.py`)**
1. **Prompt** (one user message; reasoning models should not get a system prompt): instructions plus the operation catalogue, the row count, per-column **metadata only** (name, type, missing, unique; numeric min/max/mean; datetime min/max dates), and the question. **No raw rows ever.** Category labels are included only if `SEND_SAMPLE_VALUES=true` (default off).
2. **Call** `chat.completions.create` with `response_format={"type":"json_schema","json_schema":{"strict":true,...}}`. Strict mode requires a *flat* schema (every property required, `additionalProperties:false`, optional values as null unions), so the model returns a flat "wire" object (`WIRE_SCHEMA`) that `wire_to_plan` converts into the real plan. Filter values are strings and are coerced by the validator. Settings: model `GROQ_MODEL` (default `openai/gpt-oss-120b`), temperature 0.2, `max_completion_tokens` 4096, `reasoning_effort: low` (only sent for gpt-oss models), 60 s timeout, SDK retries disabled (the job queue does retries).
3. **Validate** with the real validator. If it fails, make **one repair call** that includes the rejected answer and the issue list. A second failure ends the job (`invalid_plan`).
4. The model may answer `operation: "unsupported"` with a reason; the job then fails with code `unsupported` and that reason.
5. API errors are classified: rate limit, connection, timeout and 5xx are *transient* (retried by the queue); auth and other 4xx are *permanent*.

**Auto-insights (`core/insights.py`)**: no AI. `suggest_insights(columns, row_count)` looks only at the stored column types and statistics and returns up to 6 `{title, plan}` items, in priority order: a trend (datetime + numeric), average-by-group (categorical + numeric), distribution (numeric), breakdown (categorical), correlation (2+ numeric), missing values (only if any), and a summary. ID-like numeric columns (all values distinct integers) are skipped, and tiny datasets get fewer. `POST /jobs/auto-insights` stores each as a job with `mode="insight"` and the plan in `preset_plan`; the worker runs it through the same validator, executor and chart picker as any other plan. Insights of one batch get staggered `created_at` values so lists (newest first) show the most informative one on top.

**Explanations (`explain.py`)**: fixed templates over the computed result (for example "Computed mean(sales) for each city across 6 rows. Highest: Rome (275); lowest: Oslo (110)."). No second LLM call.

**Planner selection (`worker/pipeline.make_plan`):** a job with a `preset_plan` uses it directly (`model` = `auto-insight`). Otherwise the question goes to Groq; with no key configured the job fails with `llm_error`. `POST /jobs` refuses typed questions up front with `409 ai_not_configured` when there is no key, and `GET /api/v1/meta` tells the UI (`ai_enabled`, accepted extensions, upload limit).

## 6. Job processing (`backend/worker/`)

Lifecycle: `QUEUED -> PROCESSING -> COMPLETED | FAILED` (a retryable failure returns to `QUEUED`).

- **Create** (`POST /jobs`): validates ownership, enforces the active-job cap, inserts a QUEUED row.
- **Claim** (`jobs.claim`): one `UPDATE ... WHERE id = (SELECT ... WHERE status='QUEUED' AND run_after <= now() ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING ...`. Atomic; concurrent workers never receive the same job. It sets a fresh random **`lock_token`**, `heartbeat_at`, and increments `attempts`.
- **Fencing:** heartbeat, complete and fail are all `... WHERE id=:id AND lock_token=:token AND status='PROCESSING'`. If a worker stalls, its job is re-queued and claimed by another worker (new token), the old worker's later writes match zero rows and are discarded. `complete` writes the status change and the result row **in one transaction**, with `ON CONFLICT (job_id) DO NOTHING`, so duplicates are harmless.
- **Heartbeat:** a thread updates `heartbeat_at` every 10 s while a job runs.
- **Stale recovery:** every 15 s each worker runs `requeue_stale`: jobs PROCESSING with no heartbeat for `JOB_STALE_SECONDS` (60) go back to QUEUED, or to FAILED (`worker_lost`) if attempts are exhausted.
- **Failures** (`worker/main._failure` maps exceptions): temporary LLM errors and unexpected exceptions are retryable; unsupported questions, invalid plans, execution errors, auth errors and a deleted dataset are not. Retry delay = `5 s * 2^(attempt-1)` plus jitter up to 5 s, bounded by `max_attempts` (default 3). User-visible messages are stored in `last_error`; internal errors show a generic message and the details go to the worker log.
- **Idle loop:** poll every 1 s when the queue is empty. The DB connection is released before the (slow) LLM call.
- **Retry endpoint:** `POST /jobs/{id}/retry` resets a FAILED job to QUEUED with 0 attempts.

## 7. HTTP API (`/api/v1`, JSON, Bearer JWT unless noted)

| Endpoint | Notes |
|---|---|
| `GET /health`, `GET /ready` (no auth, at the root) | liveness; readiness checks the DB |
| `POST /auth/register`, `POST /auth/login`, `GET /auth/me` | email (lowercased) + password 8-72 bytes; returns `{access_token, token_type, user}` |
| `POST /datasets` (multipart `file`, optional `name`) | 201 with dataset + columns + profile. Accepts `.csv`, `.tsv`, `.xlsx`, `.json`, `.jsonl` (see 4.1b). 413 too large, 422 invalid file, 409 dataset cap. |
| `GET /datasets`, `GET /datasets/{id}`, `DELETE /datasets/{id}` | list, detail with columns, delete (row + file) |
| `GET /datasets/{id}/preview?limit&offset` | limit 1-200 (default 50); raw string values, missing as `null` |
| `POST /jobs` `{dataset_id, question}` | 202; question 3-500 chars; 429 over 5 active jobs |
| `GET /jobs?limit`, `GET /jobs/{id}` | history; status, attempts, `error_code`, `last_error` |
| `GET /jobs/{id}/result` | `{job, plan, explanation, kind, table:{columns,rows,total_rows,truncated}, stats, chart, model, duration_ms}`; 409 until a result exists |
| `POST /jobs/{id}/retry` | only for FAILED jobs |

Errors always use `{"error": {"code", "message", "details"}}` (401, 404, 409, 413, 422, 429...). A resource owned by someone else returns 404, never 403.

## 8. Security model

- **Auth:** JWT (HS256, 12 h by default) with `exp` and `sub` required, algorithm pinned (no `alg=none`); bcrypt (12 rounds); login does a dummy hash for unknown users and returns an identical error to avoid user enumeration. `JWT_SECRET` has an insecure development default that logs a warning: **set a real one outside local use**.
- **Isolation:** every dataset/job query filters by `user_id`; missing and not-yours are indistinguishable.
- **No code execution:** plans are data; the executor never builds code from strings; hostile strings in filter values or column names are inert (tested).
- **LLM data exposure:** metadata and aggregate statistics only; category labels are opt-in.
- **Uploads:** size checked by `Content-Length` before the body is parsed and again while reading; row/column/dataset-count limits; files stored under server-generated UUID names (the uploaded filename is sanitised and used for display only); stored paths are re-resolved and checked to stay inside `DATA_DIR`.
- **Containers:** the app runs as a non-root user; Postgres and the API ports bind to `127.0.0.1` only.
- **Known gaps:** no rate limiting, no email verification, no password reset, no token revocation (all out of scope for v1). Stored dataset names are returned verbatim, so the frontend must render them as text (React does by default).

## 9. Configuration (`.env`, see `.env.example`)

| Variable | Default | Meaning |
|---|---|---|
| `POSTGRES_USER/PASSWORD/DB` | datapilot | database credentials |
| `DB_HOST_PORT`, `API_HOST_PORT` | 5440, 8000 | host ports (change if they clash) |
| `JWT_SECRET`, `JWT_EXPIRE_MINUTES` | dev default, 720 | token signing |
| `MAX_UPLOAD_MB`, `MAX_ROWS`, `MAX_COLUMNS`, `MAX_DATASETS_PER_USER` | 5, 200000, 100, 20 | resource limits |
| `GROQ_API_KEY` | empty | needed for typed questions only; auto-insights work without it |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model id |
| `SEND_SAMPLE_VALUES` | false | include category labels in LLM prompts |
| `JOB_MAX_ATTEMPTS`, `JOB_STALE_SECONDS` | 3, 60 | retries and stale threshold |

Settings that exist only in code (`app/config.py`, overridable by env vars of the same name): `job_backoff_base_seconds` 5, `job_heartbeat_seconds` 10, `llm_timeout_seconds` 60, `max_active_jobs_per_user` 5.

## 10. Running and testing

```bash
cp .env.example .env
docker compose up --build            # db + api (runs migrations) + worker
```
Tests run on the host against the Compose database (port 5440) in a separate `datapilot_test` database that is created automatically on first DB start:
```bash
docker compose up -d db
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # bin/ on Linux/macOS
.venv/Scripts/python -m pytest
```
`conftest.py` drops and recreates the test schema, runs the **real Alembic migrations**, truncates tables between tests, forces "no Groq key", and points `DATA_DIR` at a temp folder.

**Test strategy: deliberately small (39 tests).** Unit tests cover the profiler, plan validator, executor (hand-computed expected values, NumPy cross-checks), charts, auto-insights and the LLM modules (with a fake Groq client). Integration tests cover auth, dataset lifecycle and limits, Excel/JSON uploads, the job queue (concurrent claims, stale recovery, fencing, retries/backoff) and a full API-to-worker-to-result flow. Fixtures in `tests/fixtures.py` come from unrelated domains with deliberately awkward formatting.

## 11. Conventions and gotchas

- **Keep it simple.** Plain SQL for the queue, small modules, no frameworks beyond FastAPI, SQLAlchemy, Pandas and the Groq SDK.
- **Add tests sparingly**: a few consolidated, behaviour-focused tests per component; keep the whole suite small.
- **Never hardcode** column names, schemas or domain logic. Plans reference columns by whatever names the dataset has.
- **Versions:** Python 3.12 in the image. Pandas is pinned `>=2.2,<3` (3.x changes string handling); SQLAlchemy `<2.1`.
- **Windows/Git Bash:** Git Bash rewrites paths starting with `/` in arguments (for example `docker exec ... ls /data`); prefix with `MSYS_NO_PATHCONV=1` or use PowerShell. Another local service may already use port 5433, which is why the DB maps to 5440.
- **Git:** the owner reviews and makes all commits and pushes. Do not run git write commands or `gh` unless explicitly asked.

## 11b. Frontend (`frontend/`)

React 19 + Vite + TypeScript + Tailwind v4 + GSAP (with ScrollTrigger) + React Router. Served by nginx in the `frontend` container (port 3000), which also proxies `/api/` to the API so the browser uses one origin.

- **Routes:** `/` landing page, `/login`, `/register`, then (login required) `/app` dashboard, `/app/datasets`, `/app/datasets/:id` (**Analyze**, Profile and Preview tabs), `/app/jobs` (history) and `/app/jobs/:id` (one result, shareable). Unknown paths redirect to `/`.
- **One landing page, two builds.** `npm run build` is the local app: the landing page offers *Try the app / Log in* (or *Open the app* when signed in). `npm run build:landing` (`vite build --mode landing`, flag `VITE_LANDING_ONLY=true` from `.env.landing`) is the public Vercel build: only the landing page, with *Watch the demo* and *View source* buttons; no login, no API calls. `frontend/vercel.json` points Vercel at that build (set the Vercel project root to `frontend`). The GitHub link comes from `VITE_REPO_URL`.
- **Structure:** `src/lib` (api client with token storage and automatic sign-out on 401, auth context, `useLoad` data hook, `motion.ts` GSAP helpers, formatters, types mirroring the API), `src/components` (UI kit, layout, upload zone), `src/pages` (auth, dashboard, datasets, dataset detail), `src/landing` (hero with a looping product demo, sections).
- **Branding:** the logo files live in `frontend/public/` (`datapilot-horizontal.svg` = icon + wordmark, used by the `Logo` component in the nav, sidebar, auth pages and footer; `datapilot-icon.svg` = the mark alone, used as the favicon). The wordmark is outlined paths, so it needs no font. The supplied wordmark is black + blue, so it is meant for light backgrounds only.
- **Design system:** light, minimal. Warm off-white canvas, near-black ink, one indigo accent, hairline borders, soft shadows, Inter (self-hosted via fontsource). Tokens live in `src/index.css` (`@theme`).
- **Motion:** GSAP on the landing page (word-by-word hero reveal, typed-question demo, scroll-scrubbed progress and code reveal, count-ups, parallax); in the app, staggered entrances (`<Page>` + `data-enter`), count-up stats, skeleton loaders, and CSS hover/press transitions. Elements that GSAP reveals are hidden by CSS only when `prefers-reduced-motion: no-preference`, so reduced-motion users see everything with no animation.
- **Landing sections** (a personal project showcase, not a sales page): hero (looping demo), domain marquee, "project at a glance" stats, **demo video**, one **How it works** section (`landing/Architecture.tsx`: animated component diagram, SVG with a stacked fallback on mobile, followed by the 8-step pipeline), safe-by-design explainer, and the **setup guide** with copy buttons (`landing/Setup.tsx`). Background: fixed aurora + fading grid + grain (`components/Backdrop.tsx`), used softer inside the app.
- **Demo video:** set `VITE_DEMO_VIDEO_URL` to a YouTube or Vimeo link (embedded via youtube-nocookie / Vimeo `dnt`) or to a file (put `demo.mp4` in `frontend/public/` and use `/demo.mp4`). Optional `VITE_DEMO_VIDEO_POSTER` image. Empty shows a "coming soon" poster. The video only loads when the visitor clicks play. For Vercel, add the variable in the project settings (or in `frontend/.env.landing`); for the local Docker build it must be present at build time (e.g. in `frontend/.env`).
- **Dev:** `cd frontend && npm install && npm run dev` (Vite on 5173, proxying `/api` to localhost:8000).
- **Verification so far:** type check, both production builds, and a headless-browser walkthrough (landing, register, upload, profile, preview, mobile) with no console errors. There are no automated frontend tests, by choice (see section 10).

## 11c. Analysis workspace and dashboard (frontend)

- **Analyze tab** (`/app/datasets/:id`, default): an *Ask* bar (typed question, disabled with a hint when the server has no Groq key) plus an *Auto-insights* button, then every analysis of that dataset as a stacked `ResultCard`. `useJobs` polls every 1.5 s while any job is queued or processing.
- **`ResultCard`** (`components/ResultCard.tsx`): live progress (Queued, Analyzing, Done), then the explanation, the chart, a collapsible table and a "How this was computed" panel (the exact plan, model or "chosen from your columns", rows used). Failed jobs show a plain-language reason and a Retry button (not for "unsupported").
- **Charts** (`components/ChartView.tsx`, Recharts, lazy-loaded): bar (horizontal when long), grouped bar, line, donut, histogram, scatter, and a custom heatmap grid for correlations, all driven by the backend's chart spec. Axis numbers are compacted (`100K`).
- **History** (`/app/jobs`): filterable list (All / Completed / Running / Failed) with retry; each row opens `/app/jobs/:id`.
- **Dashboard** (`pages/Dashboard.tsx`): only components that earn their place. *Ask about your data* (dataset picker + the same Ask bar; sends you to the Analyze tab), *Continue where you left off* (latest completed result, compact), *Recent activity* (last six, failures with Retry), *Needs attention* (only when a dataset has 5%+ empty cells or duplicate rows), and a *Getting started* checklist that disappears after the first result. A brand-new account sees a single upload card.
- **Backend support:** `JobOut.dataset_name`, `DatasetOut.missing_cells/duplicate_rows`, `GET /jobs?dataset_id=`, `POST /jobs/auto-insights`, `GET /meta`.

## 12. Handover: state and next steps

**Done and verified:** everything in `backend/` (auth, datasets, engine, queue, worker, planners), Compose for db/api/worker, CI workflow file, 39 passing tests, and a real end-to-end run in the containers (upload, queue, worker, result with chart and explanation).

**Days 5 and 6 (done): frontend, landing page, analysis workspace**, see sections 11b and 11c.

**Next (Day 6):** analysis workspace (question box, create a job, poll `GET /jobs/{id}` every 1-2 s until COMPLETED or FAILED), results view (explanation, table with the `truncated` note, chart from the `chart` spec: `bar`, `line`, `pie`, `histogram`, `scatter`, `heatmap` per the contract in 4.6, optional "show plan"), job history with retry, empty/loading/error states.

**Day 7:** confirm the Vercel deployment of the landing build, confirm CI is green on GitHub, finish README, a security/edge-case pass, polish.

**First thing to do when a Groq key is available:** run several real questions (including filters, sorting and a deliberately unanswerable one) and watch the worker logs. If Groq rejects the schema, the job fails with `llm_error` and a clear message; adjust `WIRE_SCHEMA` accordingly.

**Not implemented / out of scope:** per-job timeout, rate limiting, LISTEN/NOTIFY, extra operations (duplicates, histogram, crosstab, outliers), exports, dark mode, joins, Excel/JSON ingestion.
