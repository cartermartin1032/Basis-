#!/usr/bin/env python3
"""CBOT grain session calendar for scheduled bid updates.

Weekends are closed. The dates below are full CME grain closures for
2026–2027, including observances when the holiday falls on a weekend
(Independence Day 2026 on Friday July 3, Juneteenth 2027 on Friday June 18,
Independence Day 2027 on Monday July 5, Christmas 2027 on Friday December 24).

Early-close sessions stay open, so the job still publishes while the market
is trading. Those days are not listed here: the day after Thanksgiving
(2026-11-27, 2027-11-26) and Christmas Eve 2026 (2026-12-24).
"""
import argparse
import datetime
import sys
from zoneinfo import ZoneInfo

CHICAGO = ZoneInfo("America/Chicago")

# ISO date -> holiday name. Full closures only.
HOLIDAYS = {
    "2026-01-01": "New Year's Day",
    "2026-01-19": "Martin Luther King Jr. Day",
    "2026-02-16": "Presidents Day",
    "2026-04-03": "Good Friday",
    "2026-05-25": "Memorial Day",
    "2026-06-19": "Juneteenth",
    "2026-07-03": "Independence Day",
    "2026-09-07": "Labor Day",
    "2026-11-26": "Thanksgiving",
    "2026-12-25": "Christmas",
    "2027-01-01": "New Year's Day",
    "2027-01-18": "Martin Luther King Jr. Day",
    "2027-02-15": "Presidents Day",
    "2027-03-26": "Good Friday",
    "2027-05-31": "Memorial Day",
    "2027-06-18": "Juneteenth",
    "2027-07-05": "Independence Day",
    "2027-09-06": "Labor Day",
    "2027-11-25": "Thanksgiving",
    "2027-12-24": "Christmas",
}


def chicago_today():
    return datetime.datetime.now(CHICAGO).date()


def describe(day):
    """Return ('open'|'closed', reason)."""
    if day.weekday() >= 5:
        return "closed", "weekend"
    name = HOLIDAYS.get(day.isoformat())
    if name:
        return "closed", name
    return "open", "CBOT grains are open"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="YYYY-MM-DD. Default is today's date in Chicago.")
    parser.add_argument("--status", action="store_true", help="Print only open or closed.")
    args = parser.parse_args()
    if args.date:
        day = datetime.date.fromisoformat(args.date)
    else:
        day = chicago_today()
    status, reason = describe(day)
    if args.status:
        print(status)
    else:
        print(f"{day.isoformat()} {status} {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
