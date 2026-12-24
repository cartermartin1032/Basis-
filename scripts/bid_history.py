#!/usr/bin/env python3
"""Normalize posted bid history.

Delivery labels are rebuilt from the start and end dates so Dec 2026, Dec 26,
June 27, and Fall 27 do not split one delivery into separate chart lines.
A weekend row is dropped only when it repeats the previous stored session's
prices for the same elevator, crop, and delivery dates.
"""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_bids import delivery_period, period_label


def parse_range(text):
    raw = str(text or "")
    if " to " not in raw:
        return None
    start_text, rest = raw.split(" to ", 1)
    end_text = rest.split(" (", 1)[0].strip()
    try:
        return datetime.date.fromisoformat(start_text.strip()), datetime.date.fromisoformat(end_text)
    except ValueError:
        return None


def canonical_period(text):
    parsed = parse_range(text)
    if not parsed:
        return str(text or "")
    start, end = parsed
    return delivery_period(start, end, period_label(start, end))


def range_key(text):
    parsed = parse_range(text)
    if not parsed:
        return str(text or "")
    start, end = parsed
    return f"{start.isoformat()} to {end.isoformat()}"


def normalize_row(row):
    cleaned = dict(row)
    cleaned["delivery_period"] = canonical_period(row.get("delivery_period"))
    return cleaned


def _price_key(row):
    return (
        row.get("location"),
        row.get("commodity"),
        range_key(row.get("delivery_period")),
        str(row.get("cash")),
        str(row.get("futures")),
        str(row.get("basis")),
    )


def drop_duplicate_weekends(rows):
    by_date = {}
    for row in rows:
        by_date.setdefault(row.get("date"), []).append(row)
    dates = sorted(d for d in by_date if d)
    drop = set()
    for day in dates:
        try:
            parsed = datetime.date.fromisoformat(day)
        except ValueError:
            continue
        if parsed.weekday() < 5:
            continue
        previous = [d for d in dates if d < day and datetime.date.fromisoformat(d).weekday() < 5]
        if not previous:
            continue
        prior = {_price_key(row) for row in by_date[previous[-1]]}
        weekend_rows = by_date[day]
        if weekend_rows and all(_price_key(row) in prior for row in weekend_rows):
            drop.add(day)
    if not drop:
        return list(rows), 0
    kept = [row for row in rows if row.get("date") not in drop]
    return kept, len(rows) - len(kept)


def clean_history(rows):
    normalized = [normalize_row(row) for row in rows]
    kept, dropped = drop_duplicate_weekends(normalized)
    changed = dropped or any(
        (before.get("delivery_period") or "") != (after.get("delivery_period") or "")
        for before, after in zip(rows, normalized)
    )
    return kept, changed, dropped
