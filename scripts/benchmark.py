"""End-to-end benchmark of DataPilot against the sample datasets (see generate_sample_data.py).

Runs against a LIVE stack (docker compose up) through the real HTTP API, exactly like the UI does:
  A. upload + profile the 6 datasets   -> latency, column-type accuracy (vs. what a human would expect)
  A2. upload the 3 broken files        -> must be refused cleanly, with the right reason
  B. auto-insights per dataset         -> latency, success, charts   (no AI, no Groq calls)
  C. ONE typed question per dataset    -> latency, success, and whether the answer is CORRECT
                                          (compared with the truth the generator computed on the clean data)
Only phase C calls Groq (6 calls). It runs one question at a time with a pause between them, so a small free-tier
rate limit is respected; a rate-limited question is retried after a wait.

Usage:  python scripts/benchmark.py [--base http://localhost:8000] [--data sample_data] [--pace 15] [--skip-questions]
Output: sample_data/results.json plus a summary on stdout. Uses a throwaway @example.com user (delete it afterwards).
"""
import argparse
import json
import re
import subprocess
import threading
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import httpx

TERMINAL = {"COMPLETED", "FAILED"}


def key(k):
    return str(k).strip().casefold()


def close(a, b, rel, abs_=0.0):
    try:
        return abs(float(a) - float(b)) <= max(abs_, rel * abs(float(b)))
    except (TypeError, ValueError):
        return False


def grade(truth: dict, res: dict, rel=0.01) -> tuple[bool, str]:
    """Compare a group -> value table with the truth. Fails if groups are missing, wrong, or split (e.g. by spelling)."""
    rows = res["table"]["rows"]
    got = {key(r[0]): r[-1] for r in rows}
    right = sum(1 for k, v in truth.items() if key(k) in got and close(got[key(k)], v, rel))
    split = len(got) < len(rows)
    ok = right == len(truth) and len(rows) == len(truth) and not split
    return ok, f"{right}/{len(truth)} groups correct; {len(rows)} groups returned" + (" (a group was split by inconsistent spelling)" if split else "")


class Sampler(threading.Thread):
    """Peak container memory / CPU while the benchmark runs."""
    def __init__(self):
        super().__init__(daemon=True)
        self.stop, self.peak = threading.Event(), defaultdict(lambda: {"mem_mb": 0.0, "cpu": 0.0})

    def run(self):
        while not self.stop.is_set():
            try:
                out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.MemUsage}}|{{.CPUPerc}}"], capture_output=True, text=True, timeout=15).stdout
                for line in out.strip().splitlines():
                    name, mem, cpu = line.split("|")
                    m = re.match(r"([\d.]+)\s*(MiB|GiB|KiB)", mem)
                    mb = float(m.group(1)) * {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}[m.group(2)] if m else 0.0
                    p = self.peak[name.split("-")[1] if "-" in name else name]
                    p["mem_mb"], p["cpu"] = max(p["mem_mb"], mb), max(p["cpu"], float(cpu.strip("%") or 0))
            except Exception:
                pass
            self.stop.wait(0.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--data", default="sample_data")
    ap.add_argument("--pace", type=int, default=15, help="seconds to wait between Groq questions")
    ap.add_argument("--rate-limit-wait", type=int, default=60, help="seconds to wait before retrying a rate-limited question")
    ap.add_argument("--rate-limit-retries", type=int, default=2)
    ap.add_argument("--skip-questions", action="store_true")
    a = ap.parse_args()
    data = Path(a.data)
    M = json.loads((data / "manifest.json").read_text(encoding="utf-8"))

    http = httpx.Client(base_url=a.base + "/api/v1", timeout=180)
    email = f"bench{int(time.time())}@example.com"
    http.headers["Authorization"] = "Bearer " + http.post("/auth/register", json={"email": email, "password": "benchmark-password"}).json()["access_token"]
    meta = http.get("/meta").json()
    print(f"user {email} | Groq configured: {meta['ai_enabled']}")
    sampler = Sampler()
    sampler.start()
    R: dict = {"started": datetime.now().isoformat(timespec="seconds"), "ai_enabled": meta["ai_enabled"], "user": email, "uploads": {}, "negative": {}, "insights": {}, "questions": {}}

    def wait(job_id, timeout=300):
        t0 = time.time()
        while time.time() - t0 < timeout:
            j = http.get(f"/jobs/{job_id}").json()
            if j["status"] in TERMINAL:
                return j
            time.sleep(0.5)
        return http.get(f"/jobs/{job_id}").json()

    def secs(j, a_, b_):
        return round((datetime.fromisoformat(j[b_]) - datetime.fromisoformat(j[a_])).total_seconds(), 2) if j.get(a_) and j.get(b_) else None

    # ---- A. uploads
    print("\n== A. upload + profile ==")
    ids = {}
    for n, m in M["datasets"].items():
        path = data / n
        t0 = time.perf_counter()
        r = http.post("/datasets", files={"file": (n, path.read_bytes())})
        up = time.perf_counter() - t0
        rec = {"http": r.status_code, "upload_s": round(up, 2), "size_kb": round(path.stat().st_size / 1024)}
        if r.status_code == 201:
            d = r.json()
            ids[n] = d["id"]
            got = {c["name"]: c["inferred_type"] for c in d["columns"]}
            exp = m["expected_types"]
            wrong = {c: {"got": got.get(c, "MISSING"), "expected": exp[c]} for c in exp if got.get(c) not in exp[c]}
            t0 = time.perf_counter()
            http.get(f"/datasets/{d['id']}/preview?limit=50")
            rec.update(rows=d["row_count"], cols=d["col_count"], type_accuracy=round(1 - len(wrong) / len(exp), 3), checked_cols=len(exp), wrong_types=wrong,
                       preview_s=round(time.perf_counter() - t0, 3), missing_cells=d["missing_cells"], duplicate_rows=d["duplicate_rows"], source=d["profile"].get("source_format"))
            print(f"  {n:26} {rec['rows']:>7,} rows x {rec['cols']:>2} cols | {up:5.2f}s | column types {rec['type_accuracy']:.0%} correct"
                  + (f"  (wrong: {{{', '.join(f'{c}: {v['got']}' for c, v in wrong.items())}}})" if wrong else ""))
        else:
            rec["error"] = r.json().get("error", {}).get("code")
            print(f"  {n:26} REJECTED {r.status_code} {rec['error']}")
        R["uploads"][n] = rec

    print("\n== A2. broken files must be refused cleanly ==")
    for n, code in M["negative"].items():
        t0 = time.perf_counter()
        r = http.post("/datasets", files={"file": (n, (data / "negative" / n).read_bytes())})
        got = "ACCEPTED" if r.status_code == 201 else r.json().get("error", {}).get("code")
        R["negative"][n] = {"http": r.status_code, "code": got, "expected": code, "ok": got == code, "s": round(time.perf_counter() - t0, 2)}
        print(f"  {n:16} -> HTTP {r.status_code} {got:18} (expected {code}) {'OK' if got == code else 'MISMATCH'}")

    # ---- B. auto-insights (no AI)
    print("\n== B. auto-insights (no Groq) ==")
    for n, did in ids.items():
        t0 = time.perf_counter()
        created = http.post("/jobs/auto-insights", json={"dataset_id": did}).json()
        jobs = [wait(j["id"]) for j in created]
        wall = time.perf_counter() - t0
        items = []
        for j in jobs:
            it = {"title": j["question"], "status": j["status"], "error": j["error_code"], "process_s": secs(j, "started_at", "finished_at")}
            if j["status"] == "COMPLETED":
                res = http.get(f"/jobs/{j['id']}/result").json()
                it.update(chart=(res["chart"] or {}).get("type"), rows=res["table"]["total_rows"])
            else:
                it["message"] = j["last_error"]
            items.append(it)
        ok = sum(1 for i in items if i["status"] == "COMPLETED")
        R["insights"][n] = {"wall_s": round(wall, 2), "completed": ok, "total": len(items), "jobs": items}
        print(f"  {n:26} {ok}/{len(items)} completed | {wall:5.2f}s for all | charts: {sorted({i['chart'] for i in items if i.get('chart')})}")

    # ---- C. one typed question per dataset
    if not a.skip_questions and meta["ai_enabled"]:
        print(f"\n== C. one question per dataset (Groq, one at a time, {a.pace}s apart) ==")
        for n, did in ids.items():
            m = M["datasets"][n]
            q = m["question"]
            t0 = time.perf_counter()
            job = http.post("/jobs", json={"dataset_id": did, "question": q}).json()
            j = wait(job["id"])
            rate_limited = 0
            while j["status"] == "FAILED" and j["error_code"] == "llm_unavailable" and rate_limited < a.rate_limit_retries:
                rate_limited += 1
                print(f"     (rate limited - waiting {a.rate_limit_wait}s, retry {rate_limited})")
                time.sleep(a.rate_limit_wait)
                http.post(f"/jobs/{j['id']}/retry")
                j = wait(j["id"])
            wall = time.perf_counter() - t0
            rec = {"question": q, "status": j["status"], "error": j["error_code"], "message": j["last_error"], "attempts": j["attempts"], "rate_limit_retries": rate_limited,
                   "process_s": secs(j, "started_at", "finished_at"), "wall_s": round(wall, 1)}
            if j["status"] == "COMPLETED":
                res = http.get(f"/jobs/{j['id']}/result").json()
                ok, detail = grade(next(iter(m["truths"].values())), res)
                rec.update(correct=ok, detail=detail, op=res["plan"].get("operation"), chart=(res["chart"] or {}).get("type"), model=res["model"], pipeline_ms=res["duration_ms"],
                           plan=res["plan"], head=res["table"]["rows"][:30], explanation=res["explanation"])
            else:
                rec.update(correct=False, detail=j["last_error"] or "")
            R["questions"][n] = rec
            print(f"  [{'PASS' if rec['correct'] else 'FAIL'}] {n:26} {rec['status']:9} {str(rec['process_s']) + 's':>7} | {q[:50]:50} | {rec['detail'][:80]}")
            time.sleep(a.pace)

    sampler.stop.set()
    R["peak_resources"] = {k: {"mem_mb": round(v["mem_mb"]), "cpu_pct": round(v["cpu"])} for k, v in sampler.peak.items()}
    R["finished"] = datetime.now().isoformat(timespec="seconds")
    (data / "results.json").write_text(json.dumps(R, indent=2, default=str), encoding="utf-8")
    print(f"\nwrote {data / 'results.json'} | peak resources: {R['peak_resources']}")
    print(f"BENCH_USER={email}")


if __name__ == "__main__":
    main()
