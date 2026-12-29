"""Block outbound requests to private or internal IP addresses (local script SSRF guard)."""

from __future__ import annotations

import ipaddress
import socket


class SsrfError(Exception):
    def __init__(self, message: str, kind: str = "blocked"):
        super().__init__(message)
        self.kind = kind


def is_blocked_ip(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True
    if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast:
        return True
    if addr.is_reserved or addr.is_unspecified:
        return True
    # CGNAT 100.64.0.0/10
    if addr.version == 4 and addr in ipaddress.ip_network("100.64.0.0/10"):
        return True
    return False


def assert_public_host(hostname: str) -> None:
    host = hostname.lower().rstrip(".")
    if not host:
        raise SsrfError("Missing hostname", "blocked")
    if host == "localhost" or host.endswith(".localhost"):
        raise SsrfError("Local hostname", "blocked")

    # IP literals
    try:
        ipaddress.ip_address(host)
        if is_blocked_ip(host):
            raise SsrfError(f"Internal address {host}", "blocked")
        return
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as err:
        raise SsrfError(f"{host} did not resolve", "unresolved") from err

    if not infos:
        raise SsrfError(f"{host} did not resolve", "unresolved")

    for info in infos:
        addr = info[4][0]
        if is_blocked_ip(addr):
            raise SsrfError(f"{host} resolves to internal address {addr}", "blocked")