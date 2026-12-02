#!/usr/bin/env python3
"""Dispatch Update posted bids when the last refresh is older than 90 minutes.

The primary schedule is still GitHub Actions cron, which drops runs under
load. This script is the fallback: a separate workflow calls it. It does not
fetch bids itself. When a refresh is due it workflow_dispatches the main
workflow, which keeps the plaintext-or-seal behavior in one place.

A manual run of the fallback workflow always dispatches. A scheduled run
dispatches only when both of these are stale (or missing):

- the newest successful Update posted bids run
- fetched_at in data/bids_latest.json, when that plaintext file exists

An unchanged board does not get a new commit, so fetched_at can lag a
successful check. A recent successful run suppresses the extra dispatch.
"""
import datetime
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

STALE = datetime.timedelta(minutes=90)
WORKFLOW = "bids.yml"


def parse_time(value):
    if not value:
        return None
    text = value.replace("Z", "+00:00")
    try:
        parsed = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.astimezone(datetime.timezone.utc)


def decide(last_success_at, fetched_at, now, force):
    if force:
        return True, "manual retry"
    if last_success_at is not None and now - last_success_at < STALE:
        age = int((now - last_success_at).total_seconds() // 60)
        return False, f"last successful update was {age} minutes ago"
    if fetched_at is not None and now - fetched_at < STALE:
        age = int((now - fetched_at).total_seconds() // 60)
        return False, f"fetched_at was {age} minutes ago"
    return True, "no successful bid update in the last 90 minutes"


def github_request(url, token, method="GET", body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    request.add_header("Authorization", f"Bearer {token}")
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise SystemExit(f"GitHub API {method} {url} failed: HTTP {exc.code} {detail}") from exc


def last_success(repo, token):
    status, payload = github_request(
        f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW}/runs?per_page=8",
        token,
    )
    if status != 200 or not payload:
        return None
    newest = None
    for run in payload.get("workflow_runs") or []:
        if run.get("conclusion") != "success":
            continue
        stamp = parse_time(run.get("updated_at"))
        if stamp is not None and (newest is None or stamp > newest):
            newest = stamp
    return newest


def file_fetched_at():
    path = Path("data/bids_latest.json")
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return parse_time(payload.get("fetched_at"))


def dispatch(repo, token):
    status, _payload = github_request(
        f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW}/dispatches",
        token,
        method="POST",
        body={"ref": "main", "inputs": {"respect_calendar": "true"}},
    )
    if status not in (204, 200):
        raise SystemExit(f"workflow dispatch returned HTTP {status}")


def main():
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    force = os.environ.get("BIDS_RETRY_FORCE", "") == "true"
    if not repo or not token:
        sys.exit("GITHUB_REPOSITORY and GH_TOKEN are required")
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        success_at = last_success(repo, token)
    except SystemExit as exc:
        print(f"::warning title=Could not list workflow runs::{exc}")
        success_at = None
    fetched_at = file_fetched_at()
    due, reason = decide(success_at, fetched_at, now, force)
    print(reason)
    if not due:
        return
    dispatch(repo, token)
    print("Dispatched Update posted bids.")


if __name__ == "__main__":
    main()
