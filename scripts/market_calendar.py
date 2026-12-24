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


# Grain day session ends about 1:20 PM Central. A later run still belongs to
# that session, even if GitHub starts it the next UTC morning.
SESSION_CLOSE = datetime.time(13, 20)


def chicago_today():
    return datetime.datetime.now(CHICAGO).date()


def bid_session_date(now=None):
    """Date stamped on a fetched bid board.

    Use the Chicago calendar date on a CBOT trading day, including a late
    evening run that has already crossed midnight UTC. On a weekend or full
    holiday, use the most recent session whose close has passed.
    """
    if now is None:
        now = datetime.datetime.now(datetime.timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    day = now.astimezone(CHICAGO).date()
    if is_trading_day(day):
        return day
    return last_elapsed_session(now) or day


def default_through(day=None):
    """Last delivery month to fetch: 12 months after the Chicago session month."""
    day = day or chicago_today()
    month_index = day.year * 12 + (day.month - 1) + 12
    year, month = divmod(month_index, 12)
    return f"{year:04d}-{month + 1:02d}"


def describe(day):
    """Return ('open'|'closed', reason)."""
    if day.weekday() >= 5:
        return "closed", "weekend"
    name = HOLIDAYS.get(day.isoformat())
    if name:
        return "closed", name
    return "open", "CBOT grains are open"


def is_trading_day(day):
    return describe(day)[0] == "open"


def session_close(day):
    return datetime.datetime.combine(day, SESSION_CLOSE, tzinfo=CHICAGO)


def last_elapsed_session(now):
    """Most recent trading day whose 1:20 PM CT close is already in the past."""
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    now_ct = now.astimezone(CHICAGO)
    day = now_ct.date()
    for _ in range(21):
        if is_trading_day(day) and session_close(day) <= now_ct:
            return day
        day -= datetime.timedelta(days=1)
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="YYYY-MM-DD. Default is today's date in Chicago.")
    parser.add_argument("--now", help="ISO timestamp. Used with --last-session, --session-date, and --through.")
    parser.add_argument("--status", action="store_true", help="Print only open or closed.")
    parser.add_argument("--last-session", action="store_true", help="Print the trading day whose close has passed.")
    parser.add_argument("--session-date", action="store_true", help="Print the date a bid fetch should stamp.")
    parser.add_argument("--through", action="store_true", help="Print the rolling delivery-month cutoff.")
    args = parser.parse_args()
    if args.session_date or args.through:
        now = datetime.datetime.fromisoformat(args.now) if args.now else datetime.datetime.now(CHICAGO)
        if now.tzinfo is None:
            now = now.replace(tzinfo=CHICAGO)
        if args.session_date:
            print(bid_session_date(now).isoformat())
        else:
            print(default_through(bid_session_date(now)))
        return 0
    if args.last_session:
        now = datetime.datetime.fromisoformat(args.now) if args.now else datetime.datetime.now(CHICAGO)
        if now.tzinfo is None:
            now = now.replace(tzinfo=CHICAGO)
        day = last_elapsed_session(now)
        print("none" if day is None else day.isoformat())
        return 0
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
