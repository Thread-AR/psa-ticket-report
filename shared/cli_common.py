"""Arguments shared by every PSA connector script."""

from __future__ import annotations

import argparse

from shared.monthly_sizing import DEFAULT_REPORT_DAYS


def add_common_report_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_REPORT_DAYS,
        help=f"Lookback window in days (default: {DEFAULT_REPORT_DAYS})",
    )
    parser.add_argument(
        "--msp-name",
        type=str,
        default="Your MSP",
        help="Your company name — appears in the report title (default: Your MSP)",
    )
    parser.add_argument(
        "--exclude-boards",
        type=str,
        default=None,
        help="Comma-separated board/queue/team names and/or IDs to exclude",
    )
    parser.add_argument(
        "--exclude-children",
        action="store_true",
        help="Do not count child/problem tickets (only parent tickets)",
    )
    parser.add_argument(
        "--exclude-sources",
        type=str,
        default=None,
        help="Comma-separated ticket source IDs to exclude (use --list-sources to find IDs)",
    )