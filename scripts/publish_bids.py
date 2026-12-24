#!/usr/bin/env python3
"""Turn a fetch_bids.py CSV into data/bids_latest.json and append new rows to data/bids_history.csv.

History is deduped by date + location + commodity + delivery period. Re-runs on the
same day refresh the latest board without adding another history row. When the
board and history are already current, the files are left untouched so the
workflow can skip the commit.
"""
import csv
import json
import sys
import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bid_history import canonical_period, clean_history

FIELDS = ["date", "commodity", "location", "delivery_period", "cash", "futures_month", "futures", "basis"]
LOC_ORDER = ["ADM Havana", "Cargill Havana", "Lakeside Havana"]


def num(value):
    return round(float(value), 4)


def sort_key(row):
    crop = {"Corn": 0, "Soybeans": 1}.get(row["commodity"], 2)
    try:
        loc = LOC_ORDER.index(row["location"])
    except ValueError:
        loc = 100
    return (crop, loc, row["location"], row["delivery_period"])


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: publish_bids.py fetch.csv")
    src = Path(sys.argv[1])
    root = Path("data")
    root.mkdir(exist_ok=True)
    latest_path = root / "bids_latest.json"
    hist_path = root / "bids_history.csv"

    with src.open(newline="") as handle:
        fetched = list(csv.DictReader(handle))
    rows = []
    for raw in fetched:
        try:
            row = {
                "date": raw["date"],
                "commodity": raw["commodity"],
                "location": raw["location"],
                "delivery_period": canonical_period(raw["delivery_period"]),
                "cash": num(raw["cash"]),
                "futures_month": raw["futures_month"],
                "futures": num(raw["futures"]),
                "basis": num(raw["basis"]),
            }
        except (KeyError, TypeError, ValueError) as exc:
            sys.exit(f"bad bid row: {exc}")
        rows.append(row)
    if not rows:
        sys.exit("no bids in fetch; leaving published data unchanged")
    rows.sort(key=sort_key)

    meta_path = src.with_suffix(".meta.json")
    notes, sources = [], {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        notes = list(meta.get("notes") or [])
        sources = dict(meta.get("sources") or {})

    existing_hist = []
    if hist_path.exists() and hist_path.stat().st_size:
        with hist_path.open(newline="") as handle:
            existing_hist = list(csv.DictReader(handle))
    existing_hist, history_cleaned, dropped_weekends = clean_history(existing_hist)
    if dropped_weekends:
        print(f"dropped {dropped_weekends} duplicate weekend history rows")
    seen = {(r["date"], r["location"], r["commodity"], r["delivery_period"]) for r in existing_hist}
    added = 0
    for row in rows:
        key = (row["date"], row["location"], row["commodity"], row["delivery_period"])
        if key in seen:
            continue
        seen.add(key)
        existing_hist.append({
            "date": row["date"],
            "commodity": row["commodity"],
            "location": row["location"],
            "delivery_period": row["delivery_period"],
            "cash": f"{row['cash']:.4f}",
            "futures_month": row["futures_month"],
            "futures": f"{row['futures']:.4f}",
            "basis": f"{row['basis']:.4f}",
        })
        added += 1

    previous = None
    if latest_path.exists() and latest_path.stat().st_size:
        try:
            previous = json.loads(latest_path.read_text())
        except json.JSONDecodeError:
            previous = None
    same_board = False
    if isinstance(previous, dict) and isinstance(previous.get("bids"), list):
        old_rows = []
        for raw in previous["bids"]:
            old_rows.append({
                "date": raw["date"],
                "commodity": raw["commodity"],
                "location": raw["location"],
                "delivery_period": canonical_period(raw["delivery_period"]),
                "cash": num(raw["cash"]),
                "futures_month": raw.get("futures_month") or "",
                "futures": num(raw["futures"]),
                "basis": num(raw["basis"]),
            })
        old_rows.sort(key=sort_key)
        same_board = (
            old_rows == rows
            and list(previous.get("notes") or []) == notes
            and dict(previous.get("sources") or {}) == sources
        )
    if same_board and added == 0 and not history_cleaned:
        print(f"no bid changes ({len(rows)} bids); leaving published files untouched")
        return

    fetched_at = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    latest_path.write_text(json.dumps({
        "fetched_at": fetched_at,
        "notes": notes,
        "sources": sources,
        "bids": rows,
    }, indent=2) + "\n")
    with hist_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for row in existing_hist:
            writer.writerow({field: row[field] for field in FIELDS})
    print(f"latest {len(rows)} bids, history +{added} (total {len(existing_hist)})")


if __name__ == "__main__":
    main()
