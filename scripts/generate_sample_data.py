"""Generates a small set of realistic, deliberately IMPERFECT sample datasets for testing DataPilot end to end.

Real data is messy: inconsistent spellings, mixed formats, blanks, outliers, duplicates, nested structures.
Six datasets (2 CSV, 2 Excel, 2 JSON) and three bad files (1 per format) are written, and manifest.json records:
  - the flaws in each dataset,
  - the column types a human would expect,
  - "truths": the correct answer to the benchmark question, computed on the CLEAN data before the mess was added.

Deterministic (fixed seed), no network. Usage:  python scripts/generate_sample_data.py [output_dir]
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "sample_data")
rng = np.random.default_rng(2026)
MANIFEST: dict = {"datasets": {}, "negative": {}}

FIRST = ["Ava", "Liam", "Noah", "Emma", "Olivia", "Mia", "Lucas", "Ethan", "Sofia", "Amir", "Priya", "Wei", "Chen", "Yuki", "Fatima",
         "Omar", "Elena", "Mateo", "Hana", "Ivan", "Zoe", "Kofi", "Anya", "Diego", "Leila", "Tomas", "Ingrid", "Raj", "Nina", "Jonas"]
LAST = ["Smith", "Garcia", "Kim", "Patel", "Nguyen", "Müller", "Rossi", "Silva", "Cohen", "Okafor", "Tanaka", "Ivanov", "Haddad", "Larsen",
        "Moreau", "Kowalski", "Singh", "Lopez", "Brown", "Wilson", "Dubois", "Santos", "Novak", "Fischer", "Costa"]


def names(n):
    return [f"{a} {b}" for a, b in zip(rng.choice(FIRST, n), rng.choice(LAST, n))]


def blank(values, frac, token=""):
    """Replace a fraction of values with a blank/NA token."""
    arr = np.array(values, dtype=object)
    arr[rng.random(len(arr)) < frac] = token
    return arr


def messy_case(values, frac):
    """Inconsistent spelling: different case and stray whitespace on a fraction of values."""
    out = []
    for v in values:
        r = rng.random()
        out.append(v.lower() if r < frac / 3 else v.upper() if r < 2 * frac / 3 else v + " " if r < frac else v)
    return np.array(out, dtype=object)


def with_duplicates(df, frac):
    extra = df.sample(int(len(df) * frac), random_state=1)
    return pd.concat([df, extra]).sample(frac=1, random_state=2).reset_index(drop=True)


def register(file, domain, fmt, rows, flaws, expected, truths, question):
    MANIFEST["datasets"][file] = {"domain": domain, "format": fmt, "rows": rows, "flaws": flaws, "expected_types": expected, "truths": truths, "question": question}


# ----------------------------------------------------------------------------------------------------------------
# CSV
def hr_employees():
    n = 2500
    depts = np.array(["Engineering", "Sales", "Marketing", "Finance", "HR", "Operations", "Support", "Legal"])
    dept = rng.choice(depts, n, p=[.28, .22, .10, .08, .05, .15, .09, .03])
    base = dict(zip(depts, [98000, 78000, 72000, 85000, 68000, 66000, 58000, 105000]))
    level = rng.choice(6, n, p=[.25, .30, .22, .14, .07, .02])
    salary = (np.array([base[d] for d in dept]) * (1 + 0.18 * level) * rng.normal(1, 0.08, n)).round(-2)
    salary[rng.choice(n, 5, replace=False)] *= 20  # fat-finger outliers
    rating = np.clip(rng.normal(3.4, 0.8, n).round(), 1, 5)
    truth = pd.DataFrame({"dept": dept, "rating": rating}).groupby("dept")["rating"].mean().round(3).to_dict()

    sal_txt = np.where(rng.random(n) < 0.7, [f"${s:,.0f}" for s in salary], [f"{s:.0f}" for s in salary]).astype(object)
    sal_txt[rng.random(n) < 0.03] = "N/A"
    hire = pd.to_datetime("2010-01-01") + pd.to_timedelta(rng.integers(0, 5400, n), unit="D")
    hire_txt = hire.strftime("%Y-%m-%d").to_numpy(dtype=object)
    mixed = rng.random(n) < 0.05
    hire_txt[mixed] = hire[mixed].strftime("%d/%m/%Y")  # a second system's format
    age = rng.integers(21, 65, n).astype(object)
    age[rng.random(n) < 0.02] = ""
    age[rng.choice(n, 3, replace=False)] = 0
    age[rng.choice(n, 2, replace=False)] = 150
    df = pd.DataFrame({
        "employee_id": [f"E{i:05d}" for i in range(1, n + 1)], "full_name": names(n), "department": messy_case(dept, 0.12),
        "job_level": [f"L{l + 1}" for l in level], "salary": sal_txt, "hire_date": hire_txt, "age": age,
        "remote": blank(rng.choice(["Yes", "No"], n, p=[.35, .65]), 0.10), "rating": blank(rating.astype(int), 0.08),
        "zip": [f"{z:05d}" for z in rng.choice(np.arange(1000, 99000, 297), n)]})
    df = with_duplicates(df, 0.015)
    df.to_csv(OUT / "hr_employees.csv", index=False)
    register("hr_employees.csv", "HR / people analytics", "csv", len(df),
             ["department spelled inconsistently (case, trailing spaces)", "salary mixes $85,000 / 85000 / N/A", "5% of hire dates in dd/mm/yyyy",
              "impossible ages (0, 150)", "salary outliers x20", "blank ratings/ages/remote", "1.5% duplicate rows", "zip codes with leading zeros"],
             {"employee_id": ["text"], "full_name": ["text"], "department": ["categorical"], "job_level": ["categorical"], "salary": ["numeric"], "hire_date": ["datetime"],
              "age": ["numeric"], "remote": ["boolean"], "rating": ["numeric"], "zip": ["categorical", "text"]},
             {"avg_rating_by_department": truth}, "What is the average performance rating by department?")


def retail_sales():
    n = 20000
    days = pd.date_range("2023-01-01", "2024-12-31")
    w = 1 + 0.6 * days.month.isin([11, 12]) + 0.25 * (days.dayofweek >= 5) + 0.2 * (days.month == 7)
    od = rng.choice(days, n, p=(w / w.sum()))
    cats = {"Electronics": 220, "Grocery": 12, "Clothing": 45, "Home": 60, "Toys": 28, "Beauty": 25, "Sports": 70, "Books": 18}
    cat = rng.choice(list(cats), n, p=[.12, .3, .16, .12, .08, .09, .08, .05])
    qty = rng.choice([1, 2, 3, 4, 5, 6], n, p=[.5, .25, .12, .07, .04, .02])
    price = np.array([cats[c] for c in cat]) * rng.lognormal(0, 0.35, n)
    disc = rng.choice([0, 5, 10, 15, 20], n, p=[.55, .15, .15, .1, .05])
    qty = np.where(rng.random(n) < 0.02, -qty, qty)  # returns
    total = (qty * price * (1 - disc / 100)).round(2)
    truths = {"revenue_by_category": pd.Series(total).groupby(cat).sum().round(2).to_dict()}
    total_txt = np.array([f"{t:.2f}" for t in total], dtype=object)
    big = rng.random(n) < 0.005
    total_txt[big] = [f"${t:,.2f}" for t in total[big]]  # a few rows exported with currency formatting
    stores = ["Downtown", "Mall North", "Airport", "Riverside", "Uptown", "Westfield", "Harbor", "Old Town", "Eastgate", "Lakeside", "Central", "Plaza"]
    products = {c: [f"{c[:3].upper()}-{i:02d}" for i in range(1, 9)] for c in cats}
    df = pd.DataFrame({
        "order_id": [f"ORD-{100000 + i}" for i in range(n)], "order_date": pd.DatetimeIndex(od).strftime("%Y-%m-%d"), "store": rng.choice(stores, n),
        "product_category": cat, "product": [rng.choice(products[c]) for c in cat], "quantity": qty, "unit_price": price.round(2),
        "discount": blank([f"{d}%" for d in disc], 0.30), "total_amount": total_txt,
        "payment_method": blank(rng.choice(["Card", "Cash", "Mobile", "Gift card"], n, p=[.62, .2, .15, .03]), 0.04),
        "customer_id": [f"C{c:05d}" for c in rng.integers(1, 4000, n)], "loyalty_member": rng.choice(["Y", "N"], n, p=[.4, .6])})
    df.sort_values("order_date").to_csv(OUT / "retail_sales.csv", index=False)
    register("retail_sales.csv", "Retail / e-commerce", "csv", n,
             ["20,000 rows (a performance check)", "returns as negative quantities", "discount stored as '10%' text with 30% blank",
              "a few totals formatted '$1,234.50'", "blank payment methods", "seasonality + weekend effects"],
             {"order_id": ["text"], "order_date": ["datetime"], "store": ["categorical"], "product_category": ["categorical"], "product": ["categorical", "text"],
              "quantity": ["numeric"], "unit_price": ["numeric"], "discount": ["numeric"], "total_amount": ["numeric"], "payment_method": ["categorical"],
              "customer_id": ["text"], "loyalty_member": ["boolean"]}, truths, "What is the total revenue by product category?")


# ----------------------------------------------------------------------------------------------------------------
# Excel
def finance_ledger_xlsx():
    from openpyxl import Workbook
    n = 4000
    accounts = ["Cash", "Accounts Receivable", "Accounts Payable", "Payroll", "Rent", "Utilities", "Software", "Travel", "Marketing", "Legal Fees", "Insurance",
                "Office Supplies", "Consulting", "Hardware", "Taxes", "Interest", "Bank Fees", "Training", "Telecom", "Maintenance"]
    acct = rng.choice(accounts, n)
    amount = np.round(rng.lognormal(6, 1.1, n), 2)
    is_debit = rng.random(n) < 0.55
    dates = pd.to_datetime("2024-01-01") + pd.to_timedelta(np.sort(rng.integers(0, 365, n)), unit="D")
    truths = {"total_debit_by_account": pd.Series(np.where(is_debit, amount, 0.0)).groupby(acct).sum().round(2).to_dict()}
    wb = Workbook()
    ws = wb.active
    ws.title = "Ledger"
    ws.append(["date", "account", "description", "debit", "credit", "balance", "currency", "reconciled", "cost_center"])
    vendors = ["Acme Corp", "Globex", "Initech", "Umbrella", "Stark Industries", "Wayne Enterprises", "Hooli", "Soylent", "Wonka", "Cyberdyne"]
    cur = rng.choice(["USD", "EUR", "GBP"], n, p=[.85, .1, .05])
    bal = 10000.0
    for i in range(n):
        bal += -amount[i] if is_debit[i] else amount[i]
        ws.append([dates[i].date(), acct[i], f"{rng.choice(vendors)} - inv {rng.integers(1000, 9999)}", float(amount[i]) if is_debit[i] else None,
                   None if is_debit[i] else float(amount[i]), round(bal, 2), cur[i], bool(rng.random() < 0.8), int(rng.choice([1001, 1002, 1003, 1004, 2001, 2002, 3001, 3002]))])
    notes = wb.create_sheet("Notes")
    notes.append(["Prepared by Finance"])
    notes.append(["Balances are in reporting currency"])
    wb.save(OUT / "finance_ledger.xlsx")
    register("finance_ledger.xlsx", "Finance / accounting", "xlsx", n,
             ["debit and credit are mutually exclusive (blank in the other)", "real Excel dates and booleans", "a second 'Notes' sheet that must be ignored",
              "cost centers are numeric codes", "mixed currencies in one column"],
             {"date": ["datetime"], "account": ["categorical"], "description": ["text"], "debit": ["numeric"], "credit": ["numeric"], "balance": ["numeric"],
              "currency": ["categorical"], "reconciled": ["boolean"], "cost_center": ["categorical", "numeric"]}, truths, "What is the total debit by account?")


def logistics_shipments_xlsx():
    from openpyxl import Workbook
    n = 6000
    cities = ["Rotterdam", "Hamburg", "Antwerp", "Shanghai", "Singapore", "Los Angeles", "New York", "Dubai", "Mumbai", "Santos", "Tokyo", "Busan", "Felixstowe",
              "Valencia", "Genoa", "Houston", "Savannah", "Vancouver", "Sydney", "Durban"]
    carrier = rng.choice(["DHL", "FedEx", "UPS", "Maersk", "MSC", "DB Schenker"], n, p=[.2, .18, .17, .2, .15, .1])
    ship = pd.to_datetime("2023-01-01") + pd.to_timedelta(rng.integers(0, 700, n), unit="D")
    transit = np.maximum(1, rng.poisson(np.where(np.isin(carrier, ["Maersk", "MSC"]), 21, 5)))
    delay = np.maximum(0, rng.normal(1.5, 2.5, n)).round()
    delivered = ship + pd.to_timedelta(transit + delay.astype(int), unit="D")
    cost = np.round(rng.lognormal(6.2, 0.9, n), 2)
    carrier_messy = messy_case(carrier, 0.08)
    ws_status = rng.choice(["Delivered", "In transit", "Delayed", "Lost", "Returned"], n, p=[.8, .08, .08, .01, .03])
    wb = Workbook()
    ws = wb.active
    ws.title = "Shipments"
    ws.append(["shipment_id", "origin_city", "dest_city", "carrier", "weight_kg", "ship_date", "delivery_date", "status", "cost", "delay_days", "delivered_on_time"])
    kept_delay = []  # the delay as it appears in the file (blank for undelivered shipments)
    for i in range(n):
        undelivered = rng.random() < 0.06
        kept_delay.append(None if undelivered else float(delay[i]))
        ws.append([f"SH{i + 1:07d}", rng.choice(cities), rng.choice(cities), carrier_messy[i], round(float(rng.lognormal(5, 1.4)), 1), ship[i].date(),
                   None if undelivered else delivered[i].date(), ws_status[i],
                   f"€{cost[i]:,.2f}" if rng.random() < 0.4 else float(cost[i]),  # some cells are text, some numbers
                   None if undelivered else int(delay[i]), bool(delay[i] == 0)])
    wb.save(OUT / "logistics_shipments.xlsx")
    truths = {"avg_delay_by_carrier": pd.Series(kept_delay, dtype=float).groupby(carrier).mean().round(3).to_dict()}  # what an analyst gets from the file
    register("logistics_shipments.xlsx", "Logistics / supply chain", "xlsx", n,
             ["carrier names inconsistently cased (DHL / dhl / 'DHL ')", "cost mixes numbers and text like '€1,234.50'", "6% undelivered: blank delivery date and delay",
              "real Excel dates and booleans", "heavy-tailed weights"],
             {"shipment_id": ["text"], "origin_city": ["categorical"], "dest_city": ["categorical"], "carrier": ["categorical"], "weight_kg": ["numeric"],
              "ship_date": ["datetime"], "delivery_date": ["datetime"], "status": ["categorical"], "cost": ["numeric"], "delay_days": ["numeric"], "delivered_on_time": ["boolean"]},
             truths, "What is the average delay in days by carrier?")


# ----------------------------------------------------------------------------------------------------------------
# JSON
def ecommerce_orders_json():
    n = 5000
    base = datetime(2024, 1, 1)
    tiers = rng.choice(["bronze", "silver", "gold", "platinum"], n, p=[.55, .27, .15, .03])
    orders, rows = [], []
    for i in range(n):
        items = [{"sku": f"SKU-{rng.integers(100, 999)}", "qty": int(rng.integers(1, 5)), "price": round(float(rng.lognormal(3.3, 0.7)), 2)} for _ in range(int(rng.integers(1, 5)))]
        total = round(sum(it["qty"] * it["price"] for it in items), 2)
        orders.append({"order_id": 500000 + i, "created_at": (base + timedelta(seconds=int(rng.integers(0, 365 * 86400)))).strftime("%Y-%m-%dT%H:%M:%SZ"),
                       "status": str(rng.choice(["delivered", "shipped", "processing", "cancelled", "returned"], p=[.7, .12, .08, .06, .04])),
                       "customer": {"id": int(rng.integers(1, 2500)), "tier": tiers[i], "country": str(rng.choice(["US", "DE", "GB", "FR", "CA", "AU", "IN"], p=[.4, .12, .12, .08, .1, .08, .1]))},
                       "shipping": {"method": str(rng.choice(["standard", "express", "pickup"], p=[.7, .2, .1])), "cost": 0.0 if total > 100 else 5.99},
                       "payment": {"method": str(rng.choice(["card", "paypal", "invoice"], p=[.7, .22, .08])), "last4": f"{rng.integers(0, 9999):04d}"},
                       "items": items, "total": total, "coupon": None if rng.random() < 0.7 else str(rng.choice(["WELCOME10", "SUMMER", "VIP5"]))})
        rows.append((tiers[i], total))
    t = pd.DataFrame(rows, columns=["tier", "total"])
    (OUT / "ecommerce_orders.json").write_text(json.dumps(orders), encoding="utf-8")
    register("ecommerce_orders.json", "E-commerce orders (API export)", "json", n,
             ["nested customer/shipping/payment objects", "items is an array of objects", "coupon is null for 70%", "last4 digits with leading zeros"],
             {"order_id": ["numeric", "text"], "created_at": ["datetime"], "status": ["categorical"], "customer.id": ["numeric", "text"], "customer.tier": ["categorical"],
              "customer.country": ["categorical"], "shipping.method": ["categorical"], "shipping.cost": ["numeric"], "payment.method": ["categorical"],
              "payment.last4": ["categorical", "text"], "items": ["text"], "total": ["numeric"], "coupon": ["categorical"]},
             {"avg_total_by_tier": t.groupby("tier")["total"].mean().round(3).to_dict()}, "What is the average order total by customer tier?")


def app_events_jsonl():
    n = 20000
    events = ["page_view", "click", "signup", "login", "logout", "purchase", "add_to_cart", "search", "error", "share", "subscribe", "cancel"]
    ev = rng.choice(events, n, p=[.3, .25, .02, .08, .05, .03, .07, .1, .04, .03, .02, .01])
    uid = np.clip(rng.zipf(1.4, n), 1, 2000)
    start = datetime(2024, 5, 1)
    lines, dur_rows = [], []
    for i in range(n):
        props = {"device": str(rng.choice(["ios", "android", "web"], p=[.35, .3, .35])), "country": str(rng.choice(["US", "BR", "DE", "IN", "JP"]))}
        if rng.random() < 0.6:
            props["plan"] = str(rng.choice(["free", "pro", "team"], p=[.6, .3, .1]))
        if ev[i] in ("page_view", "search"):
            props["duration_ms"] = int(rng.lognormal(6, 0.9))
            dur_rows.append((props["device"], props["duration_ms"]))
        if ev[i] == "error":
            props["error"] = str(rng.choice(["timeout", "500", "validation", "network"]))
        if ev[i] == "purchase":
            props["amount"] = round(float(rng.lognormal(3.5, 0.8)), 2)
        lines.append(json.dumps({"ts": (start + timedelta(seconds=int(i * 130 + rng.integers(0, 120)))).isoformat() + "Z", "event": str(ev[i]), "user_id": int(uid[i]),
                                 "session_id": f"s-{rng.integers(10**8, 10**9):x}", "properties": props}))
    d = pd.DataFrame(dur_rows, columns=["device", "dur"])
    (OUT / "app_events.jsonl").write_text("\n".join(lines), encoding="utf-8")
    register("app_events.jsonl", "Product analytics events", "jsonl", n,
             ["JSON Lines", "inconsistent keys per line (properties vary by event)", "nested properties flattened to dotted columns", "sparse columns (duration only on some events)"],
             {"ts": ["datetime"], "event": ["categorical"], "user_id": ["numeric", "categorical"], "session_id": ["text"], "properties.device": ["categorical"],
              "properties.country": ["categorical"], "properties.plan": ["categorical"], "properties.duration_ms": ["numeric"], "properties.error": ["categorical"], "properties.amount": ["numeric"]},
             {"avg_duration_by_device": d.groupby("device")["dur"].mean().round(3).to_dict()}, "What is the average duration by device?")


# ----------------------------------------------------------------------------------------------------------------
def negative_cases():
    """One realistic broken file per format: they must be refused with a clear reason, not crash."""
    neg = OUT / "negative"
    neg.mkdir(exist_ok=True)
    (neg / "ragged.csv").write_text("id,name,amount\n1,Anna,10\n2,Ben,20,extra\n3,Cara\n")      # a hand-edited CSV
    (neg / "corrupt.xlsx").write_bytes(b"PK\x03\x04 truncated download, not a real workbook")     # an interrupted download
    (neg / "broken.json").write_text('[{"id": 1, "name": "Anna"}, {"id": 2, "name": ')           # a cut-off API response
    MANIFEST["negative"] = {"ragged.csv": "malformed_csv", "corrupt.xlsx": "bad_spreadsheet", "broken.json": "bad_json"}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for fn in (hr_employees, retail_sales, finance_ledger_xlsx, logistics_shipments_xlsx, ecommerce_orders_json, app_events_jsonl, negative_cases):
        fn()
    (OUT / "manifest.json").write_text(json.dumps(MANIFEST, indent=2, default=str), encoding="utf-8")
    print(f"{'file':28} {'rows':>7} {'size':>9}  benchmark question")
    for f, m in MANIFEST["datasets"].items():
        print(f"{f:28} {m['rows']:>7,} {(OUT / f).stat().st_size / 1024:>7.0f} KB  {m['question']}")
    for f in MANIFEST["negative"]:
        print(f"negative/{f:19} {'':>7} {(OUT / 'negative' / f).stat().st_size:>7} B")
