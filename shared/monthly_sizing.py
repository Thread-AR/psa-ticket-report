"""Reporting window and per-month columns — matches the web app."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

DEFAULT_REPORT_DAYS = 365
MIN_MONTH_COVERAGE_DAYS = 7
DAY_MS = 86_400_000  # used only for parity with web tests; we use timedelta in Python


def ticket_created_at(raw: str | None) -> str | None:
    if not raw:
        return None
    import re

    candidate = raw
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$", raw):
        candidate = f"{raw}Z"
    try:
        if "T" in candidate:
            dt = datetime.fromisoformat(candidate.replace("Z", "+00:00"))
        else:
            dt = datetime.strptime(raw[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def create_monthly_window(days: int, end: datetime | None = None) -> dict[str, str]:
    end_dt = end or datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)
    return {
        "start": start_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "end": end_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
    }


def covered_months(window: dict[str, str]) -> list[dict]:
    start = datetime.fromisoformat(window["start"].replace("Z", "+00:00")).timestamp()
    end = datetime.fromisoformat(window["end"].replace("Z", "+00:00")).timestamp()
    if end <= start:
        return []

    first = datetime.fromtimestamp(start, tz=timezone.utc)
    cursor = datetime(first.year, first.month, 1, tzinfo=timezone.utc)
    months = []
    while cursor.timestamp() < end and len(months) < 38:
        if cursor.month == 12:
            nxt = datetime(cursor.year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            nxt = datetime(cursor.year, cursor.month + 1, 1, tzinfo=timezone.utc)
        month_start = max(start, cursor.timestamp())
        month_end = min(end, nxt.timestamp())
        days = (month_end - month_start) / 86400.0
        label = cursor.strftime("%Y-%m")
        months.append(
            {
                "month": label,
                "days": days,
                "eligible": days + 1e-9 >= MIN_MONTH_COVERAGE_DAYS,
            }
        )
        cursor = nxt
    return months


def month_labels_for_window(window: dict[str, str]) -> list[str]:
    return [m["month"] for m in covered_months(window)]