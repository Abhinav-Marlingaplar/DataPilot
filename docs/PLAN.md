# DataPilot: Approved Plan (v1.1)

Amendments to the original proposal, as approved:

1. **No Parquet.** Uploaded CSVs live on a persistent Docker volume (`/data/datasets/<uuid>.csv`); paths and metadata live in PostgreSQL.
2. **No raw rows go to Groq by default.** The LLM context is built only from column names, inferred types, null/unique counts and aggregate statistics (min/max/mean, top-category *labels* with counts, date ranges). Category labels are still data, so a `SEND_SAMPLE_VALUES` flag (default `false`) controls whether even those are included; when off, only counts and ranges are sent.
3. **Eight P0 operations:** `describe`, `aggregate`, `filter` (+ `sort`/`limit` as plan modifiers), `top_n`, `value_counts`, `correlation`, `missing_values`, `time_trend`.
   P1: `duplicates`, `histogram`, `crosstab`, `outliers`.
4. **Fenced job ownership.** Each claim generates a fresh `lock_token`. Every heartbeat, retry, completion and failure write is conditioned on `id = :id AND lock_token = :token AND status = 'PROCESSING'`. A stale worker's writes affect 0 rows and are discarded. Result insert and COMPLETED transition happen in one transaction under the same fence.
5. **Synchronous profiling with limits:** 5 MB file, max rows (200k), max columns (100), parse timeout, and profiling samples at most N rows for type inference.
6. **Groq verified (2026-12-20):**
   - `llama-3.3-70b-versatile` is deprecated (shutdown 2026-08-16 per Groq's deprecation page), so it is **not** the default.
   - Default model: `openai/gpt-oss-120b` (production tier, 131k context, 65k max output) with `response_format: json_schema`, `strict: true` (constrained decoding; documented for gpt-oss-20b/120b).
   - Strict-mode rules: every property in `required`, `additionalProperties: false`, optional fields as `["type","null"]`. The wire schema is therefore **flat** (an `operation` enum plus one params object with nullable fields), then re-validated into the stricter discriminated-union Pydantic models server-side.
   - Reasoning model: set `reasoning_effort` low, `max_completion_tokens` generous (default 1024 can truncate), no streaming. Model name is configurable. `openai/gpt-oss-20b` is the cheap fallback.
   - The docs don't state whether reasoning effort affects schema adherence; the validator and the single repair call cover that.
7. **Demo mode is deterministic:** keyword/regex rules plus fuzzy column-name matching, no randomness, no network. Covers the 8 operations only; anything else returns "unsupported in demo mode".

## Final P0 scope

Auth (JWT) · CSV upload/validate/profile/preview/delete · 8 operations with validator + Pandas executor · Groq planner (strict JSON schema, one repair call) · deterministic demo mode · Postgres queue (atomic claim, fenced ownership, bounded retries with backoff, stale recovery) · deterministic chart selection (bar, line, pie, histogram-of-values, scatter) · job history · Docker Compose one-command startup, migrations, health checks · README · CI · separate landing page.

P1: suggested questions, extra operations, CSV/PNG export, plan transparency panel, dark mode, job events log, follow-ups.
P2: joins, Excel/JSON ingest, LISTEN/NOTIFY, scheduled analyses, rate limiting, object storage.
