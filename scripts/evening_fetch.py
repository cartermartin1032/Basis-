#!/usr/bin/env python3
"""Decide whether this evening's CBOT close has already been published.

The daily job runs at 21:37 UTC, with backups at 22:47 and 23:17 UTC.
A scheduled backup should not fetch again once a publish from 21:00 UTC
or later exists on this UTC date. Morning and manual fetches do not count,
so the close snapshot still runs. A manual workflow_dispatch does not call this.
"""
import datetime
import json
import subprocess
import sys
from pathlib import Path

EVENING_HOUR_UTC = 21


def parse_time(value):
    if not value:
        return None
    text = str(value).strip().replace("Z", "+00:00")
    try:
        parsed = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.astimezone(datetime.timezone.utc)


def already_published(published_at, now):
    if published_at is None:
        return False
    published_at = published_at.astimezone(datetime.timezone.utc)
    now = now.astimezone(datetime.timezone.utc)
    return published_at.date() == now.date() and published_at.hour >= EVENING_HOUR_UTC


def published_at():
    latest = Path("data/bids_latest.json")
    if latest.is_file():
        try:
            stamp = parse_time(json.loads(latest.read_text()).get("fetched_at"))
        except (OSError, json.JSONDecodeError, TypeError):
            stamp = None
        if stamp is not None:
            return stamp
    result = subprocess.run(
        ["git", "log", "-1", "--format=%cI", "--", "data/bids_latest.json", "data/bids.enc.json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return parse_time(result.stdout.strip())


def main():
    if "--already" not in sys.argv:
        sys.exit("usage: evening_fetch.py --already")
    stamp = published_at()
    done = already_published(stamp, datetime.datetime.now(datetime.timezone.utc))
    if stamp is None:
        print("no published bid timestamp")
    else:
        print(f"published at {stamp.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    print("already" if done else "needed")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
