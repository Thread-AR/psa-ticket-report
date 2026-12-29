#!/usr/bin/env python3
"""
Thread Ticket Volume Report — Autotask connector
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.board_filters import board_api_filter, source_api_filter
from shared.cli_common import add_common_report_args
from shared.http_client import (
    autotask_cursor_problem,
    autotask_zone_ok,
    psa_request,
)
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

ZONE_LOOKUP_URL = "https://webservices.autotask.net/atservicesrest/v1.0/zoneInformation"
COMPANY_ID_BATCH_SIZE = 200
MAX_PAGES = 3000
PAGE_SIZE = 500


def load_credentials():
    username = os.environ.get("AUTOTASK_USERNAME") or input("Autotask API Username: ").strip()
    secret = os.environ.get("AUTOTASK_SECRET") or getpass.getpass("Autotask API Secret: ").strip()
    integration_code = os.environ.get("AUTOTASK_INTEGRATION_CODE") or input(
        "Autotask API Integration Code: "
    ).strip()
    return {"username": username, "secret": secret, "integration_code": integration_code}


def secret_values(creds):
    return [creds["secret"], creds["username"], creds["integration_code"]]


def build_auth_headers(creds):
    return {
        "UserName": creds["username"],
        "Secret": creds["secret"],
        "ApiIntegrationCode": creds["integration_code"],
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def get_zone_base_url(creds):
    url = f"{ZONE_LOOKUP_URL}?user={quote(creds['username'])}"
    resp = psa_request("GET", url, psa="autotask", secrets=secret_values(creds))
    zone_url = resp.json().get("url")
    if not zone_url:
        raise SystemExit("Autotask did not return a zone for this API user.")
    return autotask_zone_ok(zone_url.rstrip("/")) + "/v1.0"


def numeric_ids(ids):
    return [int(i) for i in ids if str(i).isdigit()]


def ticket_filter_body(window, filters):
    conditions = [
        {"op": "gte", "field": "createDate", "value": window["start"]},
        {"op": "lt", "field": "createDate", "value": window["end"]},
    ]
    include = numeric_ids(filters.get("include_board_ids") or [])
    exclude = numeric_ids(filters.get("exclude_board_ids") or [])
    if include:
        conditions.append({"op": "in", "field": "queueID", "value": include})
    elif exclude:
        conditions.append({"op": "notIn", "field": "queueID", "value": exclude})
    inc_src = numeric_ids(filters.get("include_source_ids") or [])
    exc_src = numeric_ids(filters.get("exclude_source_ids") or [])
    if inc_src:
        conditions.append({"op": "in", "field": "source", "value": inc_src})
    elif exc_src:
        conditions.append(
            {
                "op": "or",
                "items": [
                    {"op": "notIn", "field": "source", "value": exc_src},
                    {"op": "notExist", "field": "source"},
                ],
            }
        )
    if filters.get("exclude_children"):
        conditions.append({"op": "notExist", "field": "problemTicketID"})
    return {
        "MaxRecords": PAGE_SIZE,
        "IncludeFields": ["id", "companyID", "queueID", "problemTicketID", "source", "createDate"],
        "Filter": conditions,
    }


def fetch_queues(creds, base_url):
    headers = build_auth_headers(creds)
    url = f"{base_url}/Tickets/entityInformation/fields"
    resp = psa_request("GET", url, psa="autotask", headers=headers, secrets=secret_values(creds))
    fields = resp.json().get("fields", [])
    queue_field = next((f for f in fields if (f.get("name") or "").lower() == "queueid"), None)
    if not queue_field:
        return []
    return [
        {"id": str(v["value"]), "name": v.get("label")}
        for v in queue_field.get("picklistValues", [])
        if v.get("isActive", True) is not False
    ]


def fetch_sources(creds, base_url):
    headers = build_auth_headers(creds)
    url = f"{base_url}/Tickets/entityInformation/fields"
    resp = psa_request("GET", url, psa="autotask", headers=headers, secrets=secret_values(creds))
    fields = resp.json().get("fields", [])
    field = next((f for f in fields if (f.get("name") or "").lower() == "source"), None)
    if not field:
        return []
    return [
        {"id": str(v["value"]), "name": v.get("label")}
        for v in field.get("picklistValues", [])
        if v.get("isActive", True) is not False
    ]


def fetch_company_names(creds, base_url, company_ids):
    headers = build_auth_headers(creds)
    url = f"{base_url}/Companies/query"
    names = {}
    company_ids = sorted(company_ids)
    for i in range(0, len(company_ids), COMPANY_ID_BATCH_SIZE):
        chunk = company_ids[i : i + COMPANY_ID_BATCH_SIZE]
        body = {
            "MaxRecords": COMPANY_ID_BATCH_SIZE,
            "IncludeFields": ["id", "companyName"],
            "Filter": [{"op": "in", "field": "id", "value": chunk}],
        }
        resp = psa_request(
            "POST", url, psa="autotask", headers=headers, json=body, secrets=secret_values(creds)
        )
        for company in resp.json().get("items", []):
            names[company["id"]] = company.get("companyName")
    return names


def fetch_tickets(creds, base_url, window, filters, excluded_names, queue_names, skip_source_ids, only_source_ids):
    headers = build_auth_headers(creds)
    body = ticket_filter_body(window, filters)
    url = f"{base_url}/Tickets/query"
    normalized = []
    excluded_board_count = 0
    page = 0

    while url:
        page += 1
        if page > MAX_PAGES:
            raise SystemExit(
                f"Stopped after {MAX_PAGES:,} pages so the report does not run forever. "
                "Try fewer days or more queue exclusions."
            )
        if page > 1:
            problem = autotask_cursor_problem(url, base_url)
            if problem:
                raise SystemExit("Could not follow Autotask pagination safely.")

        resp = psa_request(
            "POST", url, psa="autotask", headers=headers, json=body, secrets=secret_values(creds)
        )
        page_json = resp.json()
        batch = page_json.get("items", [])
        company_ids = {
            t["companyID"] for t in batch if t.get("companyID") is not None
        }
        names_by_id = fetch_company_names(creds, base_url, company_ids) if company_ids else {}

        for t in batch:
            qid = t.get("queueID")
            qname = queue_names.get(qid) or queue_names.get(str(qid))
            if excluded_names and is_board_excluded(qid, qname, excluded_names):
                excluded_board_count += 1
                continue
            if filters.get("exclude_children") and t.get("problemTicketID"):
                continue
            sid = str(t.get("source")) if t.get("source") is not None else None
            if sid and sid in skip_source_ids:
                continue
            if only_source_ids is not None and not (sid and sid in only_source_ids):
                continue
            cid = t.get("companyID")
            if cid is None:
                continue
            normalized.append(
                {
                    "customer_id": cid,
                    "customer_name": names_by_id.get(cid),
                    "created_at": ticket_created_at(t.get("createDate")),
                }
            )

        print(f"  fetched page {page} ({len(batch)} tickets, {len(normalized)} kept so far)")
        url = (page_json.get("pageDetails") or {}).get("nextPageUrl")

    return normalized, excluded_board_count


def main():
    parser = argparse.ArgumentParser(description="Thread Ticket Volume Report — Autotask")
    add_common_report_args(parser)
    parser.add_argument("--list-boards", action="store_true", help="List ticket Queues and exit")
    parser.add_argument("--list-sources", action="store_true", help="List ticket sources and exit")
    args = parser.parse_args()

    print("Thread Ticket Volume Report Tool — Autotask")
    print("This runs locally. Your credentials and ticket data never leave this machine.\n")

    creds = load_credentials()
    print("\nResolving your Autotask zone...")
    base_url = get_zone_base_url(creds)

    if args.list_boards:
        queues = fetch_queues(creds, base_url)
        print("\nTicket Queues in this Autotask instance:")
        for q in sorted(queues, key=lambda x: (x["name"] or "").lower()):
            print(f"  {q['id']:>6}  {q['name']}")
        return

    if args.list_sources:
        sources = fetch_sources(creds, base_url)
        print("\nTicket sources in this Autotask instance:")
        for s in sorted(sources, key=lambda x: (x["name"] or "").lower()):
            print(f"  {s['id']:>6}  {s['name']}")
        return

    excluded_tokens = parse_board_exclusions(args.exclude_boards)
    excluded_sources = parse_source_exclusions(args.exclude_sources)
    window = create_monthly_window(args.days)

    queues = fetch_queues(creds, base_url)
    queue_names = {q["id"]: q["name"] for q in queues}
    queue_names.update({int(q["id"]): q["name"] for q in queues if str(q["id"]).isdigit()})

    api_filters = {}
    if excluded_tokens:
        api_filters.update(board_api_filter(queues, excluded_tokens))

    only_source_ids = None
    skip_source_ids = excluded_sources
    if excluded_sources:
        sources = fetch_sources(creds, base_url)
        sf = source_api_filter(sources, excluded_sources)
        api_filters.update(sf)
        if "include_source_ids" in sf:
            only_source_ids = set(sf["include_source_ids"])
            skip_source_ids = set()

    if args.exclude_children:
        api_filters["exclude_children"] = True

    print(f"\nFetching tickets for the last {args.days} days...")
    normalized, excluded_count = fetch_tickets(
        creds,
        base_url,
        window,
        api_filters,
        excluded_tokens,
        queue_names,
        skip_source_ids,
        only_source_ids,
    )
    print(f"Retrieved {len(normalized)} tickets.")
    if excluded_tokens:
        print(f"Excluded {excluded_count} tickets matching your queue filter.")

    counts, names, monthly = aggregate_by_customer(normalized)
    rows, mapping = anonymize(counts, names, monthly)

    report_path = write_report(
        rows,
        args.days,
        psa_name="Autotask",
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