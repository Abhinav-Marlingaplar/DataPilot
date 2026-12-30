# DataPilot: Product Requirements

> Status snapshot (Day 6 of 7): the product works end to end. Uploads (CSV, TSV, Excel, JSON), profiling, auto-insights, typed questions (with a Groq key), charts, history and the dashboard are built. Remaining: deployment, live-Groq checks and polish. See [Roadmap and status](#9-roadmap-and-status). For how it is built, read [architecture.md](architecture.md).

## 1. What DataPilot is

DataPilot is an AI-assisted data analysis tool that works on **any tabular file** (CSV, TSV, Excel or JSON), from any domain. A user uploads a file, DataPilot works out what the columns are, and the user either asks questions in plain English or clicks **Auto-insights** ("average salary by department", "monthly trend of sales", "which columns have missing values?"). The answer comes back as an explanation, a table and a chart.

The defining design rule: **the AI plans, Pandas calculates.** The language model turns a question into a small, structured *analysis plan* (JSON). That plan is validated against the real dataset and executed by deterministic Pandas code. The model never runs code, never writes SQL, and never sees the data rows. This makes answers reproducible, auditable and safe.

The app is built to run **locally** with one command (`docker compose up --build`). Only a separate marketing landing page is intended for public hosting (Vercel).

## 2. Problem and goals

**Problem.** Non-programmers cannot easily explore a spreadsheet beyond simple filters, and "chat with your data" tools that let an LLM write and run code are unpredictable and unsafe.

**Goals**

1. Work on **arbitrary tabular data**. No hardcoded column names, schemas or domain logic anywhere.
2. Give **correct, deterministic** numbers. The same plan on the same data always gives the same result.
3. Be **safe by construction**. No arbitrary Python or SQL is ever executed, and raw rows are never sent to the LLM.
4. Be **reliable**. Analyses run as background jobs with retries, crash recovery and a visible history.
5. Be **useful without an API key**: *Auto-insights* analyse any dataset with no AI at all; typed questions need a Groq key.
6. Stay **simple and maintainable**: a modular monolith plus one worker process, PostgreSQL as the only infrastructure.

**Non-goals (v1).** Kafka, Redis, Celery or any distributed workers; microservices or Kubernetes; RAG or vector databases; multi-agent systems; arbitrary SQL or Python execution; PDF, image, audio or video ingestion; large-scale data processing; real-time collaboration; enterprise permissions; hosting the application in the cloud.

## 3. Users

- **Primary:** an analyst, manager or student with a CSV and questions, with no coding ability.
- **Secondary:** a developer or reviewer evaluating the project, who needs it to start in one command and demonstrate well, even with no API key (via Auto-insights).

Each user has their own account and sees only their own datasets and jobs.

## 4. Core user flow

1. **Sign up / log in** with email and password.
2. **Upload a CSV** (max 5 MB). DataPilot validates it, detects each column's type and shows a profile: row and column counts, missing values, unique counts, and statistics.
3. **Preview** the data (paginated) and manage datasets (list, inspect, delete).
4. **Ask a question** about a dataset. This creates a background *job* (QUEUED, then PROCESSING, then COMPLETED or FAILED).
5. **View the result:** a short explanation, a table, a chart chosen from the shape of the result, and (for transparency) the plan that was executed.
6. **Review job history**: past questions, status, errors, and a retry button for failed jobs.

## 5. Features

Priorities: **P0** essential for v1, **P1** optional if time allows, **P2** future. "Done" means implemented and tested in the backend.

### 5.1 Accounts and data isolation
| Feature | Pri | Status |
|---|---|---|
| Register, login, `/me` with JWT; bcrypt password hashing | P0 | Done |
| Every dataset and job query is scoped to its owner; other users' items return 404 | P0 | Done |

### 5.2 Dataset management and profiling
| Feature | Pri | Status |
|---|---|---|
| CSV/TSV upload with limits (5 MB, 200,000 rows, 100 columns, 20 datasets per user) | P0 | Done |
| Encoding detection (UTF-8/BOM, cp1252, latin-1), delimiter detection (`, ; tab \|`), messy header repair | P0 | Done |
| Automatic type detection: numeric, categorical, boolean, datetime, text (handles `$1,200`, `45%`, `(500)`, dd/mm dates, leading-zero IDs) | P0 | Done |
| Profile: row/column counts, missing and unique counts, per-type statistics, duplicate rows | P0 | Done |
| Paginated preview; delete (removes row and file) | P0 | Done |
| Dataset list, upload, profile and preview UI | P0 | Done |

### 5.3 Natural-language analysis
Supported operations (the complete v1 catalogue): `describe`, `filter` (list rows, sort, limit), `aggregate` (group by + sum/mean/median/min/max/count/nunique), `top_n`, `value_counts` (auto-bins large numeric columns), `correlation` (Pearson/Spearman), `missing_values`, `time_trend` (day/week/month/quarter/year). Any of them can be preceded by up to 5 row filters (`==`, `!=`, `>`, `>=`, `<`, `<=`, `in`, `not_in`, `between`, `contains`, `is_null`, `not_null`).

| Feature | Pri | Status |
|---|---|---|
| Groq planner with strict JSON schema output and one automatic repair attempt | P0 | Done (not yet exercised against the live API: no key was available) |
| **Auto-insights**: up to 6 analyses chosen deterministically from a dataset's column types (trend, average by group, distribution, breakdown, correlation, missing values, summary), with charts, no key needed | P0 | Done |
| Semantic validation against the real schema; helpful errors ("did you mean...") | P0 | Done |
| Plain-language explanation of each result (templates) | P0 | Done |
| Questions that cannot be answered are reported as "unsupported" with a reason | P0 | Done |
| Distinct counts, duplicates, histograms, crosstabs, outliers as extra operations | P1 | Not started |
| Suggested questions generated from the dataset profile | P1 | Not started |
| Follow-up questions that reuse the previous plan | P1 | Not started |
| Joins across files, Excel/JSON ingestion | P2 | Not started |

### 5.4 Results and visualisation
| Feature | Pri | Status |
|---|---|---|
| Deterministic chart selection: bar, grouped bar, line, pie, histogram, scatter, correlation heatmap; or none when a table is better | P0 | Done (chart *spec* produced by the backend) |
| Chart and table rendering in the browser (Recharts, loaded on demand) | P0 | Done |
| "Show the plan" panel; export result as CSV, chart as PNG | P1 | Not started |

### 5.5 Background jobs
| Feature | Pri | Status |
|---|---|---|
| PostgreSQL-backed queue with a separate Python worker | P0 | Done |
| States QUEUED, PROCESSING, COMPLETED, FAILED; attempt counter and error details | P0 | Done |
| Atomic claiming; only the job's current owner can update it (stale workers cannot overwrite newer results) | P0 | Done |
| Bounded retries with exponential backoff for temporary failures only | P0 | Done |
| Recovery of jobs whose worker died; idempotent result storage | P0 | Done |
| Per-user cap on active jobs (5) | P0 | Done |
| Job history and retry UI (History page, per-result page, retry on failure) | P0 | Done |
| Per-job wall-clock timeout | P1 | Not implemented (operations are fast at the size limits; see architecture.md) |

### 5.6 Platform
| Feature | Pri | Status |
|---|---|---|
| Docker Compose (db, api, worker), one-command start, `.env` config, migrations on start, health checks, persistent volumes | P0 | Done (frontend container to be added Day 5) |
| GitHub Actions CI running the backend tests | P0 | Written; not yet run on GitHub |
| Setup documentation (README) | P0 | Started; to be finished Day 7 |
| Frontend: auth, dashboard, dataset manager, profile/preview | P0 | Done |
| Frontend: analysis workspace (Analyze tab), results, job history, redesigned dashboard | P0 | Done |
| Landing page (GSAP animations), used locally with Log in and deployable to Vercel as a landing-only build | P0 | Done (Vercel deployment itself still to be done by the owner) |
| Dark mode; job event log | P1 | Not started |
| Per-user rate limiting; LISTEN/NOTIFY instead of polling; scheduled analyses; saved dashboards | P2 | Not started |

## 6. Two ways to analyse a dataset

**Auto-insights** (no key needed). One click queues up to six analyses picked from the dataset's own columns, for example "Average salary by department", "Salary over time", "Distribution of age", "How the numeric columns relate", "Missing values by column". Which ones appear depends only on the column types, so it works on any data. Each comes back with an explanation and a chart.

**Typed questions** (needs a Groq key). Questions such as "average salary in Engineering where age is over 30", "which region sold the most?" or "top 5 products by revenue" are turned into a plan by the LLM. Filters, sorting and several metrics at once are supported. Questions that can't be answered with the supported analyses come back with a clear reason.

## 7. Constraints

- Runs locally; CPU only; free and open-source tooling; no paid infrastructure.
- Initial CSV limit 5 MB (configurable).
- Keep LLM token use low: metadata-only prompts (about 1-2k tokens), no second LLM call for explanations.
- Seven-day build; keep the architecture and the code easy to understand.

## 8. Success criteria

- `docker compose up --build` on a clean clone starts everything healthy and the app is usable with no API key.
- Datasets from unrelated domains (healthcare, sports, IoT, network logs, HR) upload, profile correctly and answer questions without any code change.
- Numbers match independent calculation (tests compare against hand-computed values and NumPy).
- Killing a worker mid-job never loses or duplicates a result.
- No user can read another user's data.

## 9. Roadmap and status

| Day | Scope | Status |
|---|---|---|
| 1 | Compose stack, schema + migrations, JWT auth, health endpoints | Done |
| 2 | CSV upload, validation, dynamic profiler, preview, dataset CRUD | Done |
| 3 | Plan schema, validator, Pandas executor, chart selection | Done |
| 4 | Job queue + worker (fenced ownership, retries, recovery), Groq planner, jobs API | Done |
| 5 | Frontend foundation + landing page: auth, layout, dashboard, dataset manager, upload, profile, preview; frontend container in Compose | Done |
| 6 | Analysis workspace, status polling, results table, Recharts charts, job history, error/empty states | **Next** |
| 7 | Vercel deployment check, CI check on GitHub, README, security/edge-case pass, polish, buffer | Pending |

## 10. Risks and open items

- **Groq not tested live.** The request follows Groq's documented strict-mode JSON schema, but it has only been tested with a fake client. First task when a key is available: run a few real questions. Groq's model lineup changes; the default `openai/gpt-oss-120b` was verified in the docs on 2026-12-20, and the model name is configurable via `GROQ_MODEL`.
- **Auto-insights are a fixed set of analysis types.** They adapt to the data but are not free-form; free-form needs a Groq key.
- **CI has not run on GitHub yet.** It expects Postgres on port 5440 and provisions it itself.
- **No per-job timeout.** Heavy plans are bounded only by the dataset size limits.
- **Type inference is heuristic.** A numeric-looking ID column (for example 5-digit zip codes without leading zeros) is typed numeric. European decimal commas (`1,5`) are not parsed as numbers.

## 11. Glossary

- **Plan:** the structured JSON description of an analysis (operation, columns, filters). The only thing the AI produces.
- **Profile:** the detected types and statistics for each column of a dataset.
- **Job:** one queued question about one dataset, with status, attempts and (when done) a result.
- **Auto-insights:** analyses generated from a dataset's column types, with no AI involved.
- **Fencing / lock token:** a per-claim random token that lets only the current owner of a job update it.
