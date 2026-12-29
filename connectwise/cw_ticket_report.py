#!/usr/bin/env python3
"""
Thread Ticket Volume Report — ConnectWise Manage connector
"""

from __future__ import annotations

import argparse
import base64
import getpass
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.allowed_urls import (
    CW_CLOUD_URLS,
    cw_canonical_site_url,
    warn_if_non_standard_connectwise_site,
)
from shared.board_filters import board_api_filter, numeric_ids, source_api_filter
from shared.cli_common import add_common_report_args
from shared.http_client import psa_request
from shared.monthly_sizing import create_monthly_window, ticket_created_at
from shared.report_utils import (
    aggregate_by_customer,
    anonymize,
    is_board_excluded,
    parse_board_exclusions,
    parse_source_exclusions,
    write_local_mapping,
    write_report,
)

MAX_PAGES = 3000
PAGE_SIZE = 1000

# Override with the CW_CLIENT_ID environment variable if Thread rotates the integration id.
DEFAULT_CLIENT_ID = "86d92ab9-1329-4360-bade-82d11c909eb2"


def _iso_z(value: str) -> str:
    return re.sub(r"\.\d+Z$", "Z", value.replace(".000Z", "Z"))


def load_credentials(*, quiet_custom_warning: bool = False):
    company_id = os.environ.get("CW_COMPANY_ID") or input("ConnectWise Company ID: ").strip()
    public_key = os.environ.get("CW_PUBLIC_KEY") or input("ConnectWise API Public Key: ").strip()
    private_key = os.environ.get("CW_PRIVATE_KEY") or getpass.getpass("ConnectWise API Private Key: ").strip()
    client_id = os.environ.get("CW_CLIENT_ID", DEFAULT_CLIENT_ID)
    raw_site = os.environ.get("CW_SITE_URL")
    if not raw_site:
        print("\nConnectWise site address:")
        for i, (url, label) in enumerate(CW_CLOUD_URLS, start=1):
            print(f"  {i}. {label}")
            print(f"     {url}")
        custom_num = len(CW_CLOUD_URLS) + 1
        print(f"  {custom_num}. Custom address (self-hosted or non-standard URL)")
        choice = input(
            "\nEnter a number from the list, or paste your full https:// site address: "
        ).strip()
        if choice.isdigit():
            n = int(choice)
            if 1 <= n <= len(CW_CLOUD_URLS):
                raw_site = CW_CLOUD_URLS[n - 1][0]
            elif n == custom_num:
                raw_site = input("Custom ConnectWise site URL (https://…): ").strip()
            else:
                raise SystemExit("Invalid selection.")
        else:
            raw_site = choice

    site_url = cw_canonical_site_url(raw_site)
    warn_if_non_standard_connectwise_site(site_url, quiet=quiet_custom_warning)

    return {
        "company_id": company_id,
        "public_key": public_key,
        "private_key": private_key,
        "client_id": client_id,
        "site_url": site_url,
    }


def secret_values(creds):
    return [creds["private_key"], creds["public_key"], creds["company_id"], creds["client_id"]]


def build_auth_header(creds):
    combined = f"{creds['company_id']}+{creds['public_key']}:{creds['private_key']}"
    encoded = base64.b64encode(combined.encode("utf-8")).decode("utf-8")
    return {
        "Authorization": f"Basic {encoded}",
        "clientId": creds["client_id"],
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


def api_base(creds):
    return f"{creds['site_url']}/v4_6_release/apis/3.0"


def cw_conditions(since_iso: str, end_iso: str | None, filters: dict, after_id: int) -> str:
    parts = [f"dateEntered>=[{_iso_z(since_iso)}]"]
    if end_iso:
        parts.append(f"dateEntered<[{_iso_z(end_iso)}]")
    include = numeric_ids(filters.get("include_board_ids") or [])
    exclude = numeric_ids(filters.get("exclude_board_ids") or [])
    if include:
        parts.append(f"board/id in ({','.join(include)})")
    elif exclude:
        parts.append(f"board/id not in ({','.join(exclude)})")
    inc_src = numeric_ids(filters.get("include_source_ids") or [])
    exc_src = numeric_ids(filters.get("exclude_source_ids") or [])
    if inc_src:
        parts.append(f"source/id in ({','.join(inc_src)})")
    elif exc_src:
        parts.append(f"(source/id not in ({','.join(exc_src)}) or source/id = null)")
    if filters.get("exclude_children"):
        parts.append("parentTicketId = null")
    if after_id > 0:
        parts.append(f"id>{after_id}")
    return " and ".join(parts)


def fetch_boards(creds):
    headers = build_auth_header(creds)
    url = f"{api_base(creds)}/service/boards"
    resp = psa_request(
        "GET",
        url,
        psa="connectwise",
        headers=headers,
        params={"fields": "id,name", "pageSize": 1000, "orderBy": "name"},
        secrets=secret_values(creds),
    )
    return [{"id": b["id"], "name": b.get("name")} for b in resp.json()]


def fetch_sources(creds):
    headers = build_auth_header(creds)
    url = f"{api_base(creds)}/service/sources"
    resp = psa_request(
        "GET",
        url,
        psa="connectwise",
        headers=headers,
        params={"fields": "id,name", "pageSize": 1000, "orderBy": "name"},
        secrets=secret_values(creds),
    )
    return [{"id": str(r["id"]), "name": r.get("name")} for r in resp.json()]


def fetch_tickets(creds, window, filters, excluded_names, skip_source_ids, only_source_ids):
    headers = build_auth_header(creds)
    base = f"{api_base(creds)}/service/tickets"
    fields = "id,company/id,company/name,board/id,board/name,parentTicketId,source/id,_info/dateEntered"

    normalized = []
    excluded_board_count = 0
    after_id = 0
    page = 0
    window_start = window["start"]
    window_end = window["end"]

    while True:
        page += 1
        if page > MAX_PAGES:
            raise SystemExit(
                f"Stopped after {MAX_PAGES:,} pages so the report does not run forever. "
                "Try fewer days, more board exclusions, or contact Thread for help."
            )

        params = {
            "conditions": cw_conditions(window_start, window_end, filters, after_id),
            "fields": fields,
            "page": "1",
            "pageSize": str(PAGE_SIZE),
            "orderBy": "id asc",
        }
        resp = psa_request(
            "GET",
            base,
            psa="connectwise",
            headers=headers,
            params=params,
            secrets=secret_values(creds),
        )
        batch = resp.json()
        if not batch:
            break

        last_id = after_id
        for t in batch:
            tid = t.get("id")
            if isinstance(tid, int) and tid > last_id:
                last_id = tid

            board = t.get("board") or {}
            bname = board.get("name") or ""
            if excluded_names and is_board_excluded(
                board.get("id"), bname, excluded_names
            ):
                excluded_board_count += 1
                continue

            if filters.get("exclude_children") and t.get("parentTicketId"):
                continue

            source = t.get("source") or {}
            sid = str(source.get("id")) if source.get("id") is not None else None
            if sid and sid in skip_source_ids:
                continue
            if only_source_ids is not None and not (sid and sid in only_source_ids):
                continue

            created_raw = (t.get("_info") or {}).get("dateEntered")
            created_at = ticket_created_at(created_raw)

            company = t.get("company") or {}
            cid = company.get("id")
            if cid is None:
                continue
            normalized.append(
                {
                    "customer_id": cid,
                    "customer_name": company.get("name") or company.get("identifier"),
                    "created_at": created_at,
                }
            )

        print(f"  fetched page {page} ({len(batch)} tickets, {len(normalized)} kept so far)")

        if len(batch) < PAGE_SIZE or last_id == after_id:
            break
        after_id = last_id

    return normalized, excluded_board_count


def main():
    parser = argparse.ArgumentParser(description="Thread Ticket Volume Report — ConnectWise Manage")
    add_common_report_args(parser)
    parser.add_argument(
        "--list-boards",
        action="store_true",
        help="List Service Boards with IDs and exit",
    )
    parser.add_argument(
        "--list-sources",
        action="store_true",
        help="List ticket sources with IDs and exit",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Do not print the extra warning for non-standard ConnectWise site addresses",
    )
    args = parser.parse_args()

    print("Thread Ticket Volume Report Tool — ConnectWise Manage")
    print("This runs locally. Your credentials and ticket data never leave this machine.\n")

    creds = load_credentials(quiet_custom_warning=args.yes)
    secrets = secret_values(creds)

    if args.list_boards:
        try:
            boards = fetch_boards(creds)
        except SystemExit as err:
            if "403" in str(err):
                raise SystemExit(
                    "Access forbidden while loading boards. Enable System > Table Setup "
                    "(Inquire = All) and allow Service / Service Board under Customize. "
                    "See connectwise/README.md."
                ) from err
            raise
        print("\nService Boards in this ConnectWise instance:")
        for b in sorted(boards, key=lambda x: (x["name"] or "").lower()):
            print(f"  {b['id']:>6}  {b['name']}")
        return

    if args.list_sources:
        sources = fetch_sources(creds)
        print("\nTicket sources in this ConnectWise instance:")
        for s in sorted(sources, key=lambda x: (x["name"] or "").lower()):
            print(f"  {s['id']:>6}  {s['name']}")
        return

    excluded_tokens = parse_board_exclusions(args.exclude_boards)
    excluded_sources = parse_source_exclusions(args.exclude_sources)
    window = create_monthly_window(args.days)

    api_filters = {}
    if excluded_tokens:
        boards = fetch_boards(creds)
        api_filters.update(board_api_filter(boards, excluded_tokens))

    source_filter = {}
    only_source_ids = None
    skip_source_ids = excluded_sources
    if excluded_sources:
        sources = fetch_sources(creds)
        source_filter = source_api_filter(sources, excluded_sources)
        api_filters.update(source_filter)
        if "include_source_ids" in source_filter:
            only_source_ids = set(source_filter["include_source_ids"])
            skip_source_ids = set()

    if args.exclude_children:
        api_filters["exclude_children"] = True

    print(f"\nFetching tickets for the last {args.days} days...")
    normalized, excluded_count = fetch_tickets(
        creds,
        window,
        api_filters,
        excluded_tokens,
        skip_source_ids,
        only_source_ids,
    )
    print(f"Retrieved {len(normalized)} tickets.")
    if excluded_tokens:
        print(f"Excluded {excluded_count} tickets matching your board filter.")

    counts, names, monthly = aggregate_by_customer(normalized)
    rows, mapping = anonymize(counts, names, monthly)

    report_path = write_report(
        rows,
        args.days,
        psa_name="ConnectWise Manage",
        msp_name=args.msp_name,
        monthly_window=window,
    )
    mapping_path = write_local_mapping(mapping, msp_name=args.msp_name, days=args.days)

    print("\nDone!\n")
    print(f"  Anonymized report (share this with your Thread rep): {report_path}")
    print(f"  Local-only name mapping (keep this, do NOT share):   {mapping_path}\n")
    print(f"Total customers: {len(rows)}   Total tickets: {sum(r['ticket_count'] for r in rows)}")


if __name__ == "__main__":
    main()