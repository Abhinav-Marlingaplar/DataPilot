# DataPilot: Test Data and Benchmark

A small, repeatable end-to-end check against realistic, deliberately imperfect data. It drives the **running app through its HTTP API**, the same way the browser does.

```bash
docker compose up -d                                    # the stack must be running (a Groq key in .env enables the questions step)
python scripts/generate_sample_data.py                  # writes sample_data/ (git-ignored, deterministic)
python scripts/benchmark.py                             # uploads, auto-insights, one question per dataset -> sample_data/results.json
python scripts/summarize_benchmark.py                   # compact summary
```
The benchmark creates a throwaway `bench…@example.com` user; delete it afterwards. Only the questions step calls Groq (6 calls, one at a time, 15 s apart, so a small free-tier limit is respected).

## The data (`scripts/generate_sample_data.py`)
Fixed seed, no network. Each dataset is built from clean random data modelled on its domain, the **correct answer to the benchmark question is computed on the clean data first**, and only then is real-world mess added. `manifest.json` records each dataset's flaws, the column types a human would expect, and the truth.

| File | Format | Rows | Realistic flaws |
|---|---|---|---|
| `hr_employees.csv` | CSV | 2,537 | department spelled 31 ways for 8 departments; salary as `$85,000` / `85000` / `N/A`; 5% of dates in dd/mm/yyyy; ages 0 and 150; outliers; blanks; duplicate rows; zip codes with leading zeros |
| `retail_sales.csv` | CSV | 20,000 | returns as negative quantities; discount as `10%` text with blanks; some totals as `$1,234.50`; blank payment methods; seasonality |
| `finance_ledger.xlsx` | Excel | 4,000 | debit and credit are mutually exclusive; real Excel dates and booleans; a second "Notes" sheet to ignore; mixed currencies |
| `logistics_shipments.xlsx` | Excel | 6,000 | carrier spelled 21 ways for 6 carriers; cost mixes numbers and `€1,234.50` text; 6% undelivered (blank dates) |
| `ecommerce_orders.json` | JSON | 5,000 | nested customer / shipping / payment objects; an array of items; coupon null for 70% |
| `app_events.jsonl` | JSON Lines | 20,000 | different keys per line; nested properties; sparse columns |
| `negative/ragged.csv`, `corrupt.xlsx`, `broken.json` | | | one broken file per format: they must be refused with a clear reason |

## Results (2026-12-31, openai/gpt-oss-120b on the Groq free tier)
| Check | Result |
|---|---|
| Upload and profile | 6/6 accepted (57,537 rows). **65/65 column types correct.** 20,000 rows take about 1.6 s (about 12,000 rows/s) |
| Broken files | 3/3 refused with the right error (`malformed_csv`, `bad_spreadsheet`, `bad_json`) |
| Auto-insights | **36/36 completed**, 6 per dataset in 1.6 to 3.7 s total, with line, bar, histogram, pie, heatmap and scatter charts |
| Typed questions | **6/6 completed, 0 rate-limit errors.** Every AI plan chose the right operation and columns on the first attempt (no repair needed). Each took 0.7 to 1.4 s including the Groq call. **6/6 answers were numerically correct** (checked against the answer computed on the clean data). |
| Resources (peak) | worker 140 MB and about 1 core; API 143 MB |

### What the first run found, and the fix
On the first run 2 of 6 answers were wrong: grouping treated `Engineering`, `engineering` and `Engineering ` as different values, so "average rating by department" returned 23 groups instead of 8, and "average delay by carrier" 15 instead of 6. The AI's plans were right; the data layer was too literal. **Fixed:** grouping and value counts now treat values that differ only by case or surrounding spaces as one group, shown under its most common spelling (filters already worked this way). A third mismatch turned out to be a mistake in the benchmark's own expected answer (it included shipments whose delay is blank in the file), which was also corrected.

## Other observations
- **Concurrency vs the free tier:** an earlier exploratory run sent about 90 questions with 4 in parallel. About half failed with Groq rate-limit errors after the app's 3 short retries; two returned HTTP 400 (the cause was not captured at the time; the app now records Groq's explanation). Sequential, paced calls had no rate-limit problems.
- **Questions the engine cannot express** are refused with a clear reason rather than answered wrongly: conditions joined with OR ("age below 18 or above 100"), an hourly trend, percentiles, and comparing two columns row by row.
- **Sentinel values** such as `-999` for "no reading" are treated as real numbers, which distorts averages.
- **Excel with the data on a later sheet** (a cover page first) imports the cover page; only the first sheet with data is read.
- **Decimal commas** (`87,5`) are not parsed as numbers.
