# DataPilot

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

AI-assisted data analysis for any spreadsheet. Upload a CSV, Excel or JSON file, ask questions in plain English (or click Auto-insights), and get answers with charts. The LLM only plans the analysis — every number is calculated by Pandas.

## Features

- Works on any tabular file — CSV, TSV, Excel (`.xlsx`) and JSON — with automatic column-type detection
- Plain-English questions become validated JSON plans via an LLM (Groq); no generated code or SQL is ever executed
- Deterministic Pandas execution: the same plan on the same data always gives the same answer
- Auto-insights: one click picks up to six analyses and charts from the dataset's own columns, no API key needed
- Automatic chart selection (bar, line, pie, histogram, scatter, correlation heatmap)
- PostgreSQL-backed job queue with atomic claiming, retries with backoff and crash recovery
- Private by design: the LLM sees only column names and summary statistics, never your rows

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, GSAP, Recharts |
| Backend | FastAPI, SQLAlchemy, Alembic |
| Analysis | Pandas, NumPy |
| LLM | Groq API (optional) |
| Database & queue | PostgreSQL |
| Infra | Docker Compose, GitHub Actions |
| Tests | Pytest |

## Prerequisites

Docker Desktop. A free [Groq](https://console.groq.com) API key is optional — it is only needed for typed questions.

## Installation

```bash
git clone https://github.com/Abhinav-Marlingaplar/DataPilot.git
cd DataPilot
cp .env.example .env   # Windows: Copy-Item .env.example .env
docker compose up --build
```

App: `http://localhost:3000` · API docs: `http://localhost:8000/docs`

To ask your own questions, set `GROQ_API_KEY` in `.env` and run `docker compose up -d`. Auto-insights work without it. Set a real `JWT_SECRET` before using DataPilot beyond local testing.

## Usage

1. Create an account and upload a file (up to 5 MB).
2. Click **Auto-insights**, or type a question and press **Ask**.
3. Review the explanation, chart, table and the exact plan that was run. Past analyses are in **History**.

## Testing

```bash
docker compose up -d db
cd backend && pip install -r requirements.txt && pytest
```

`scripts/` generates realistic, messy sample datasets and runs an end-to-end benchmark against the live app (results in [docs/benchmark.md](docs/benchmark.md)):

```bash
python scripts/generate_sample_data.py
python scripts/benchmark.py
```

## More

- [Architecture](docs/architecture.md) · [Requirements](docs/prd.md) · [Plan and status](docs/PLAN.md)
- The frontend also builds as a landing-page-only site for Vercel: `npm run build:landing` (set the root directory to `frontend`).

## Author

**Author:** [Abhinav Marlingaplar](https://github.com/Abhinav-Marlingaplar)
