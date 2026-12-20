# DataPilot

AI-powered, domain-independent data analysis. Upload a CSV, ask questions in plain English, get validated Pandas-computed results with tables and charts. The LLM only *plans*; it never executes anything.

> Status: Day 3 of 7 (auth, datasets + profiling, analysis plan schema, validator, Pandas executor, chart selection). See [docs/PLAN.md](docs/PLAN.md).

## Quick start

```bash
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

API: http://localhost:8000 (`/health`, `/ready`, `/docs`). Without `GROQ_API_KEY` the app runs in deterministic demo mode.

## Development

```bash
docker compose up -d db                      # Postgres on localhost:5440 (DB_HOST_PORT)
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # bin/ on Linux/macOS
.venv/Scripts/python -m pytest               # runs real migrations on the datapilot_test DB
```
