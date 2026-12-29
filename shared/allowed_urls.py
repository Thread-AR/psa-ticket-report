"""
PSA URL helpers.

ConnectWise: standard cloud regions are offered as presets; any valid HTTPS
origin is accepted for self-hosted or custom addresses.

Halo: halopsa.com-hosted addresses only (unchanged).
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

CW_CUSTOM_SITE_WARNING = (
    "Only use this if your ConnectWise is self-hosted or uses a custom address. "
    "Double-check the address. Your API keys will be sent to whatever address you enter."
)

HALO_HOST_PATTERN = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.halopsa\.com$",
    re.IGNORECASE,
)

HALO_BASE_URL_MESSAGE = (
    "Only HaloPSA-hosted addresses like https://yourcompany.halopsa.com are accepted."
)


def _with_https_scheme(raw: str) -> str:
    trimmed = raw.strip()
    if re.match(r"^[a-z][a-z0-9+.-]*://", trimmed, re.I):
        return trimmed
    return f"https://{trimmed}"


def cw_site_url_format_problem(raw: str, *, allow_port: bool = True) -> str | None:
    """None if the value is a usable ConnectWise site URL; otherwise an error message."""
    if not isinstance(raw, str) or not raw.strip():
        return "A ConnectWise site URL is required."
    try:
        parsed = urlparse(_with_https_scheme(raw))
    except ValueError:
        return "That is not a valid URL."
    if parsed.scheme.lower() != "https":
        return "The ConnectWise URL must start with https://."
    if parsed.username or parsed.password:
        return "The URL must not contain a username or password."
    if not parsed.hostname:
        return "That is not a valid URL."
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return "Use only the site address (for example https://na.myconnectwise.net), with no path after it."
    if parsed.port and not allow_port:
        return "Use the standard cloud address without a port number."
    if parsed.port and not (1 <= parsed.port <= 65535):
        return "That port number is not valid."
    return None


def cw_canonical_site_url(raw: str, *, allow_port: bool = True) -> str:
    problem = cw_site_url_format_problem(raw, allow_port=allow_port)
    if problem:
        raise SystemExit(problem)
    parsed = urlparse(_with_https_scheme(raw))
    host = parsed.hostname.lower()
    origin = f"https://{host}"
    if parsed.port:
        origin = f"{origin}:{parsed.port}"
    return origin


def cw_is_standard_cloud_url(raw: str) -> bool:
    """True when the host is one of the four ConnectWise cloud regions."""
    try:
        canonical = cw_canonical_site_url(raw, allow_port=False)
    except SystemExit:
        return False
    return urlparse(canonical).hostname.lower() in CW_ALLOWED_HOSTS


def warn_if_non_standard_connectwise_site(raw: str, *, quiet: bool = False) -> None:
    if quiet or cw_is_standard_cloud_url(raw):
        return
    print(f"\n*** {CW_CUSTOM_SITE_WARNING}\n")


def _canonical_halo(raw: str) -> str | None:
    trimmed = raw.strip()
    if not trimmed:
        return None
    with_scheme = _with_https_scheme(trimmed)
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
    if len(host) > 253 or not HALO_HOST_PATTERN.match(host.lower()):
        return None
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return None
    origin = f"https://{host.lower()}"
    typed = with_scheme.lower().rstrip()
    if typed not in (origin, f"{origin}/") and typed.rstrip("/") != origin:
        return None
    return origin


def halo_base_url_problem(raw: str) -> str | None:
    return None if _canonical_halo(raw) else HALO_BASE_URL_MESSAGE


def halo_canonical_base_url(raw: str) -> str:
    url = _canonical_halo(raw)
    if not url:
        raise SystemExit(HALO_BASE_URL_MESSAGE)
    return url


# Backwards-compatible name used in older tests/docs (format-only, not host lock).
def cw_site_url_problem(raw: str) -> str | None:
    return cw_site_url_format_problem(raw)