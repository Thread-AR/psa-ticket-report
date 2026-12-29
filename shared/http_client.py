"""Secure HTTP helpers for PSA connectors."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlparse

import requests

from shared.allowed_urls import (
    CW_ALLOWED_HOSTS,
    CW_SITE_URL_MESSAGE,
    HALO_HOST_PATTERN,
    HALO_BASE_URL_MESSAGE,
)
from shared.ssrf import SsrfError, assert_public_host

RETRYABLE = {429, 500, 502, 503, 504}
DEFAULT_TIMEOUT = 30


class PsaHttpError(SystemExit):
    """Raised as SystemExit with a user-safe message."""


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def scrub_secrets(text: str, secrets: list[str]) -> str:
    out = text
    for secret in secrets:
        if secret and len(secret) >= 4:
            out = out.replace(secret, "[redacted]")
    return out


def _guard_hostname(hostname: str, psa: str) -> None:
    host = hostname.lower()
    if psa == "connectwise" and host not in CW_ALLOWED_HOSTS:
        raise PsaHttpError(CW_SITE_URL_MESSAGE)
    if psa == "halo" and (len(host) > 253 or not HALO_HOST_PATTERN.match(host)):
        raise PsaHttpError(HALO_BASE_URL_MESSAGE)
    if psa == "autotask":
        if not host.endswith(".autotask.net"):
            raise PsaHttpError("Autotask returned an unexpected zone address.")
    try:
        assert_public_host(host)
    except SsrfError as err:
        if err.kind == "unresolved":
            raise PsaHttpError(
                "We could not find a server at that address. Double-check the URL."
            ) from err
        raise PsaHttpError(
            "That address points to a private or internal network, so this tool will not connect to it."
        ) from err


def validate_https_url(url: str, psa: str | None = None) -> str:
    try:
        parsed = urlparse(url)
    except ValueError:
        raise PsaHttpError("That address is not a valid URL.")
    if parsed.scheme != "https":
        raise PsaHttpError("The PSA URL must start with https://.")
    if not parsed.hostname:
        raise PsaHttpError("That address is not a valid URL.")
    if psa:
        _guard_hostname(parsed.hostname, psa)
    return url


def autotask_zone_ok(zone_url: str) -> str:
    try:
        parsed = urlparse(zone_url)
    except ValueError:
        raise PsaHttpError("Autotask returned an unexpected zone address.")
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host.endswith(".autotask.net"):
        raise PsaHttpError("Autotask returned an unexpected zone address.")
    _guard_hostname(host, "autotask")
    base = f"https://{host}"
    if parsed.port and parsed.port not in (443,):
        base = f"{base}:{parsed.port}"
    return base.rstrip("/")


def autotask_cursor_problem(cursor: str, zone_base_url: str) -> str | None:
    try:
        url = urlparse(cursor)
        zone = urlparse(zone_base_url)
    except ValueError:
        return "Cursor is not a valid URL"
    host = (url.hostname or "").lower()
    if url.scheme != "https":
        return "Cursor is not https"
    if url.username or url.password:
        return "Cursor carries credentials"
    if not host.endswith(".autotask.net"):
        return "Cursor host is not autotask.net"
    zhost = (zone.hostname or "").lower()
    if host != zhost:
        return "Cursor host does not match this account's Autotask zone"
    if not url.path.lower().startswith("/atservicesrest/"):
        return "Cursor path is not the Autotask REST API"
    return None


def _user_error(status: int, context: str) -> str:
    if status in (401, 403):
        return (
            f"The PSA rejected these credentials ({status}). "
            "Double-check the keys were copied in full and that the API user "
            "has read access to tickets and companies."
        )
    if status == 404:
        return (
            f'The PSA returned "not found" while {context}. '
            "This usually means the site URL is slightly off."
        )
    if status == 429:
        return "The PSA is rate-limiting requests. Wait a minute and run the report again."
    return "We could not complete a request to your PSA. Try again in a few minutes."


def psa_request(
    method: str,
    url: str,
    *,
    psa: str,
    secrets: list[str] | None = None,
    attempt: int = 0,
    **kwargs: Any,
) -> requests.Response:
    validate_https_url(url, psa)
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    kwargs["allow_redirects"] = False

    try:
        resp = requests.request(method, url, **kwargs)
    except requests.RequestException as err:
        if attempt < 2:
            _sleep(0.5 * (2**attempt))
            return psa_request(
                method, url, psa=psa, secrets=secrets, attempt=attempt + 1, **kwargs
            )
        raise PsaHttpError(
            "We could not connect to your PSA. Check the URL is right and reachable."
        ) from err

    if 300 <= resp.status_code < 400:
        raise PsaHttpError(
            "Your PSA tried to redirect to a different address, so we stopped. "
            "Use the exact login URL for your PSA."
        )

    if resp.status_code in RETRYABLE and attempt < 3:
        _sleep(min(8.0, 1.0 * (2**attempt)))
        return psa_request(
            method, url, psa=psa, secrets=secrets, attempt=attempt + 1, **kwargs
        )

    if not resp.ok:
        raise PsaHttpError(_user_error(resp.status_code, "loading data"))

    return resp