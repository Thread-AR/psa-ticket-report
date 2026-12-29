#!/usr/bin/env python3
"""
Thread Ticket Volume Report — HaloPSA connector
"""

from __future__ import annotations

import argparse
import getpass
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.allowed_urls import halo_canonical_base_url, halo_base_url_problem
from shared.board_filters import board_api_filter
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
PAGE_SIZE = 100


def load_credentials():
    raw_base = os.environ.get("HALO_BASE_URL")
    if not raw_base:
        raw_base = input(
            "HaloPSA site base URL (e.g. https://yourinstance.halopsa.com): "
        ).strip()
    problem = halo_base_url_problem(raw_base)
    if problem:
        raise SystemExit(problem)
    base_url = halo_canonical_base_url(raw_base)
    client_id = os.environ.get("HALO_CLIENT_ID") or input("HaloPSA API Client ID: ").strip()
    client_secret = os.environ.get("HALO_CLIENT_SECRET") or getpass.getpass(
        "HaloPSA API Client Secret: "
    ).strip()
    tenant = os.environ.get("HALO_TENANT", "").strip()
    scope = os.environ.get("HALO_SCOPE", "all").strip()
    return {
        "base_url": base_url,
        "client_id": client_id,
        "client_secret": client_secret,
        "tenant": tenant,
        "scope": scope,
    }


def secret_values(creds):
    return [creds["client_secret"], creds["client_id"]]


def get_access_token(creds):
    token_url = f"{creds['base_url']}/auth/token"
    payload = {
        "grant_type": "client_credentials",
        "client_id": creds["client_id"],
        "client_secret": creds["client_secret"],
        "scope": creds["scope"],
    }
    if creds["tenant"]:
        payload["tenant"] = creds["tenant"]
    resp = psa_request(
        "POST",
        token_url,
        psa="halo",
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        secrets=secret_values(creds),
    )
    token = resp.json().get("access_token")
    if not token:
        raise SystemExit("HaloPSA did not return an access token.")
    return token


def auth_headers(token):
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def fetch_teams(creds, token):
    resp = psa_request(
        "GET",
        f"{creds['base_url']}/api/Team",
        psa="halo",
        headers=auth_headers(token),
        secrets=secret_values(creds),
    )
    body = resp.json()
    teams = body.get("teams") if isinstance(body, dict) else body
    return [{"id": t.get("id"), "name": t.get("name")} for t in (teams or [])]


def fetch_sources(creds, token):
    auth = auth_headers(token)
    base = creds["base_url"]
    types_res = psa_request("GET", f"{base}/api/Lookup", psa="halo", headers=auth, secrets=secret_values(creds))
    types = types_res.json()
    lst = types if isinstance(types, list) else types.get("lookups", [])
    match = None
    for entry in lst:
        name = (entry.get("name") or "").strip()
        if re.match(r"^ticket\s*sources?$", name, re.I):
            match = entry
            break
        if re.match(r"^sources?$", name, re.I):
            match = entry
    if not match or match.get("id") is None:
        return []
    lid = match["id"]
    res = psa_request(
        "GET",
        f"{base}/api/Lookup?lookupid={lid}",
        psa="halo",
        headers=auth,
        secrets=secret_values(creds),
    )
    raw = res.json()
    values = raw if isinstance(raw, list) else []
    return [
        {"id": str(v["id"]), "name": v.get("name")}
        for v in values
        if v.get("id") is not None and v.get("name")
    ]


def fetch_tickets(
    creds,
    token,
    window,
    excluded_names,
    skip_source_ids,
    exclude_children,
):
    headers = auth_headers(token)
    tickets_url = f"{creds['base_url']}/api/Tickets"
    normalized = []
    excluded_count = 0
    page = 0

    while True:
        page += 1
        if page > MAX_PAGES:
            raise SystemExit(
                f"Stopped after {MAX_PAGES:,} pages so the report does not run forever. "
                "Try fewer days or more team exclusions."
            )
        params = {
            "pageinate": "true",
            "page_size": str(PAGE_SIZE),
            "page_no": str(page),
            "datesearch": "dateoccured",
            "startdate": window["start"],
            "enddate": window["end"],
        }
        resp = psa_request(
            "GET",
            tickets_url,
            psa="halo",
            headers=headers,
            params=params,
            secrets=secret_values(creds),
        )
        body = resp.json()
        batch = body.get("tickets") if isinstance(body, dict) else body
        if not batch:
            break

        for t in batch:
            if excluded_names and is_board_excluded(
                t.get("team_id"), t.get("team"), excluded_names
            ):
                excluded_count += 1
                continue
            parent = t.get("parent_id")
            if exclude_children and parent and parent > 0:
                continue
            sid = str(t.get("source")) if t.get("source") is not None else None
            if sid and sid in skip_source_ids:
                continue
            cid = t.get("client_id")
            if cid is None:
                continue
            normalized.append(
                {
                    "customer_id": cid,
                    "customer_name": t.get("client_name"),
                    "created_at": ticket_created_at(t.get("dateoccured")),
                }
            )

        print(f"  fetched page {page} ({len(batch)} tickets, {len(normalized)} kept so far)")
        if len(batch) < PAGE_SIZE:
            break

    return normalized, excluded_count


def main():
    parser = argparse.ArgumentParser(description="Thread Ticket Volume Report — HaloPSA")
    add_common_report_args(parser)
    parser.add_argument("--list-boards", action="store_true", help="List Teams and exit")
    parser.add_argument("--list-sources", action="store_true", help="List ticket sources and exit")
    args = parser.parse_args()

    print("Thread Ticket Volume Report Tool — HaloPSA")
    print("This runs locally. Your credentials and ticket data never leave this machine.\n")

    creds = load_credentials()
    print("\nAuthenticating...")
    token = get_access_token(creds)

    if args.list_boards:
        teams = fetch_teams(creds, token)
        print("\nTeams in this HaloPSA instance:")
        for t in sorted(teams, key=lambda x: (x["name"] or "").lower()):
            print(f"  {t['id']:>6}  {t['name']}")
        return

    if args.list_sources:
        sources = fetch_sources(creds, token)
        print("\nTicket sources in this HaloPSA instance:")
        for s in sorted(sources, key=lambda x: (x["name"] or "").lower()):
            print(f"  {s['id']:>6}  {s['name']}")
        return

    excluded_tokens = parse_board_exclusions(args.exclude_boards)
    skip_source_ids = parse_source_exclusions(args.exclude_sources)
    window = create_monthly_window(args.days)

    if excluded_tokens:
        teams = fetch_teams(creds, token)
        # Halo cannot filter teams in the API query; name/id matching happens while paging.
        _ = board_api_filter(teams, excluded_tokens)

    print(f"\nFetching tickets for the last {args.days} days...")
    normalized, excluded_count = fetch_tickets(
        creds,
        token,
        window,
        excluded_tokens,
        skip_source_ids,
        args.exclude_children,
    )
    print(f"Retrieved {len(normalized)} tickets.")
    if excluded_tokens:
        print(f"Excluded {excluded_count} tickets matching your team filter.")

    counts, names, monthly = aggregate_by_customer(normalized)
    rows, mapping = anonymize(counts, names, monthly)

    report_path = write_report(
        rows,
        args.days,
        psa_name="HaloPSA",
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