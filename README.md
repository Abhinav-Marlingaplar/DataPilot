# DataPilot

AI-powered, domain-independent data analysis. Upload a CSV, ask questions in plain English, get validated Pandas-computed results with tables and charts. The LLM only *plans*; it never executes anything.

> Status: Day 4 of 7 (backend complete: auth, datasets, analysis engine, job queue + worker, Groq/demo planners). See [docs/PLAN.md](docs/PLAN.md).

## Quick start

```bash
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

API: http://localhost:8000 (`/health`, `/ready`, `/docs`). Without `GROQ_API_KEY` the app runs in deterministic demo mode.

Ask a question (all calls need `Authorization: Bearer <token>` from `/api/v1/auth/login`):

1. `POST /api/v1/datasets` (multipart `file`) uploads and profiles a CSV.
2. `POST /api/v1/jobs` with `{"dataset_id": "...", "question": "average sales by city"}` queues an analysis.
3. `GET /api/v1/jobs/{id}` shows its status; `GET /api/v1/jobs/{id}/result` returns the plan, explanation, table and chart spec.

Set `GROQ_API_KEY` in `.env` to use Groq (`GROQ_MODEL`, default `openai/gpt-oss-120b`) instead of demo mode.

## Development

```bash
docker compose up -d db                      # Postgres on localhost:5440 (DB_HOST_PORT)
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # bin/ on Linux/macOS
.venv/Scripts/python -m pytest               # runs real migrations on the datapilot_test DB
```
