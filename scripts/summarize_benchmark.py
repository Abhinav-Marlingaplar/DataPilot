"""Prints a compact summary of sample_data/results.json (written by benchmark.py)."""
import json
import sys
from collections import Counter
from pathlib import Path

R = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else "sample_data/results.json").read_text(encoding="utf-8"))

ups = {n: v for n, v in R["uploads"].items() if v.get("rows")}
cols = sum(v["checked_cols"] for v in ups.values())
right = sum(round(v["type_accuracy"] * v["checked_cols"]) for v in ups.values())
print(f"A. uploads: {len(ups)}/{len(R['uploads'])} accepted, {sum(v['rows'] for v in ups.values()):,} rows | column types correct: {right}/{cols} ({right / cols:.0%})")
print("   speed (rows/s):", {n: round(v["rows"] / v["upload_s"]) for n, v in ups.items() if v["rows"] > 10000})
print(f"A2. broken files refused correctly: {sum(v['ok'] for v in R['negative'].values())}/{len(R['negative'])}")

jobs = [j for v in R["insights"].values() for j in v["jobs"]]
done = [j for j in jobs if j["status"] == "COMPLETED"]
print(f"B. auto-insights: {len(done)}/{len(jobs)} completed | charts: {dict(Counter(j.get('chart') or 'table' for j in done))} | slowest set: {max(v['wall_s'] for v in R['insights'].values())}s")

qs = R.get("questions", {})
if qs:
    ok = sum(1 for q in qs.values() if q["correct"])
    print(f"C. questions: {ok}/{len(qs)} answered correctly | completed {sum(1 for q in qs.values() if q['status'] == 'COMPLETED')}/{len(qs)} | rate-limit retries: {sum(q['rate_limit_retries'] for q in qs.values())}")
    for n, q in qs.items():
        print(f"   {'PASS' if q['correct'] else 'FAIL'} {n:26} {q['status']:9} process {q['process_s']}s | {q['detail']}")
print("peak resources:", R.get("peak_resources"))
