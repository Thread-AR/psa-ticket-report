"""
Shared logic used by every PSA connector (ConnectWise, Autotask, Halo).

Each PSA-specific script normalizes tickets to dicts with at least:
  customer_id, customer_name
and optionally created_at (ISO UTC) for monthly columns.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime, timezone

from shared.monthly_sizing import covered_months, month_labels_for_window


def aggregate_by_customer(normalized_tickets):
    """
    Returns:
      counts: {customer_id: ticket_count}
      names:  {customer_id: customer_name}
      monthly: {customer_id: {YYYY-MM: count}}
    """
    counts = defaultdict(int)
    names = {}
    monthly: dict = defaultdict(lambda: defaultdict(int))

    for t in normalized_tickets:
        cid = t.get("customer_id")
        if cid is None:
            continue
        counts[cid] += 1
        names[cid] = t.get("customer_name") or f"Customer {cid}"
        created = t.get("created_at")
        if created:
            try:
                if "T" in created:
                    dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                else:
                    dt = datetime.strptime(created[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                month = dt.astimezone(timezone.utc).strftime("%Y-%m")
                monthly[cid][month] += 1
            except ValueError:
                pass

    return counts, names, dict(monthly)


def anonymize(counts, names, monthly_by_customer=None):
    monthly_by_customer = monthly_by_customer or {}
    ordered = sorted(
        counts.items(),
        key=lambda kv: (-kv[1], (names.get(kv[0]) or "").lower()),
    )
    rows = []
    mapping = []
    for i, (cid, count) in enumerate(ordered, start=1):
        label = f"Customer {i:03d}"
        row = {"customer_label": label, "ticket_count": count}
        m = monthly_by_customer.get(cid)
        if m:
            row["monthly_tickets"] = dict(m)
        rows.append(row)
        mapping.append({"customer_label": label, "real_name": names.get(cid, ""), "ticket_count": count})
    return rows, mapping


def report_title(msp_name: str, days: int) -> str:
    return f"{msp_name} — Thread ticket report, trailing {days} days"


def write_report(
    rows,
    days,
    psa_name,
    *,
    msp_name="Your MSP",
    monthly_window=None,
    out_path="thread_ticket_report.csv",
):
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    month_cols = month_labels_for_window(monthly_window) if monthly_window else []

    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([report_title(msp_name, days)])
        writer.writerow([f"Generated {generated}"])
        writer.writerow([f"PSA: {psa_name}"])
        if monthly_window:
            writer.writerow(
                [f"Monthly window: {monthly_window['start']} to {monthly_window['end']}"]
            )
        writer.writerow([])
        writer.writerow(["Customer (anonymized)", "Ticket Count", *month_cols])
        for r in rows:
            month_data = r.get("monthly_tickets") or {}
            writer.writerow(
                [r["customer_label"], r["ticket_count"], *[month_data.get(m, 0) for m in month_cols]]
            )
    return out_path


def parse_board_exclusions(raw):
    if not raw:
        return set()
    return {token.strip().lower() for token in raw.split(",") if token.strip()}


def parse_source_exclusions(raw):
    if not raw:
        return set()
    return {token.strip() for token in raw.split(",") if token.strip()}


def is_board_excluded(board_id, board_name, excluded):
    if not excluded:
        return False
    if board_id is not None and str(board_id).lower() in excluded:
        return True
    if board_name and board_name.strip().lower() in excluded:
        return True
    return False


def write_local_mapping(mapping, *, msp_name="Your MSP", days=90, out_path="local_only_customer_mapping.csv"):
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["LOCAL ONLY — do not share. Maps anonymized labels back to real customer names."]
        )
        writer.writerow([report_title(msp_name, days)])
        writer.writerow([])
        writer.writerow(["Customer (anonymized)", "Real Customer Name", "Ticket Count"])
        for m in mapping:
            writer.writerow([m["customer_label"], m["real_name"], m.get("ticket_count", "")])
    return out_path