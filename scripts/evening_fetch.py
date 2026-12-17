#!/usr/bin/env python3
"""Decide whether the latest elapsed CBOT session is already published.

Scheduled runs target the most recent trading day whose 1:20 PM CT close
has passed, not the UTC date the runner happens to start on. A late Saturday
job still publishes Friday's close. A second run the same evening skips only
when fetched_at is already at or after that close. A push publishes as well.
"""
import datetime
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from market_calendar import last_elapsed_session, session_close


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


def session_is_published(published_at, session_day):
    if published_at is None or session_day is None:
        return False
    close = session_close(session_day).astimezone(datetime.timezone.utc)
    return published_at >= close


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
    now = datetime.datetime.now(datetime.timezone.utc)
    session_day = last_elapsed_session(now)
    stamp = published_at()
    done = session_is_published(stamp, session_day)
    if session_day is None:
        print("no elapsed CBOT session")
    else:
        close = session_close(session_day).astimezone(datetime.timezone.utc)
        print(f"session {session_day.isoformat()} close {close.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    if stamp is None:
        print("no published bid timestamp")
    else:
        print(f"published at {stamp.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    print("already" if done else "needed")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
