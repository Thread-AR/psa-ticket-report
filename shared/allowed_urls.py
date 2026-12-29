"""
PSA URL allowlists — aligned with the Thread Ticket Report web app.
Only these host patterns are contacted for ConnectWise and Halo.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

CW_CLOUD_URLS = (
    ("https://na.myconnectwise.net", "North America — na.myconnectwise.net"),
    ("https://eu.myconnectwise.net", "Europe — eu.myconnectwise.net"),
    ("https://au.myconnectwise.net", "Australia — au.myconnectwise.net"),
    ("https://za.myconnectwise.net", "South Africa — za.myconnectwise.net"),
)

CW_ALLOWED_HOSTS = frozenset(urlparse(url).hostname for url, _ in CW_CLOUD_URLS)

CW_SITE_URL_MESSAGE = (
    "Please use one of the ConnectWise cloud regions: "
    "na, eu, au, or za .myconnectwise.net "
    "(for example https://na.myconnectwise.net)."
)

HALO_HOST_PATTERN = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.halopsa\.com$",
    re.IGNORECASE,
)

HALO_BASE_URL_MESSAGE = (
    "Only HaloPSA-hosted addresses like https://yourcompany.halopsa.com are accepted."
)


def _canonical(raw: str, host_allowed) -> str | None:
    if not isinstance(raw, str):
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None
    with_scheme = trimmed if "://" in trimmed[:10] else f"https://{trimmed}"
    try:
        parsed = urlparse(with_scheme)
    except ValueError:
        return None
    if parsed.scheme.lower() != "https":
        return None
    if parsed.username or parsed.password:
        return None
    if parsed.port:
        return None
    host = parsed.hostname or ""
    if not host_allowed(host.lower()):
        return None
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return None
    origin = f"https://{host.lower()}"
    typed = with_scheme.lower().rstrip()
    if typed not in (origin, f"{origin}/"):
        # Allow harmless trailing slash only (already stripped path check).
        if typed.rstrip("/") != origin:
            return None
    return origin


def cw_site_url_problem(raw: str) -> str | None:
    return None if _canonical(raw, lambda h: h in CW_ALLOWED_HOSTS) else CW_SITE_URL_MESSAGE


def cw_canonical_site_url(raw: str) -> str:
    url = _canonical(raw, lambda h: h in CW_ALLOWED_HOSTS)
    if not url:
        raise SystemExit(CW_SITE_URL_MESSAGE)
    return url


def halo_base_url_problem(raw: str) -> str | None:
    def allowed(host: str) -> bool:
        return len(host) <= 253 and bool(HALO_HOST_PATTERN.match(host))

    return None if _canonical(raw, allowed) else HALO_BASE_URL_MESSAGE


def halo_canonical_base_url(raw: str) -> str:
    def allowed(host: str) -> bool:
        return len(host) <= 253 and bool(HALO_HOST_PATTERN.match(host))

    url = _canonical(raw, allowed)
    if not url:
        raise SystemExit(HALO_BASE_URL_MESSAGE)
    return url