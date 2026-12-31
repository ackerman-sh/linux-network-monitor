from __future__ import annotations

import socket
import time
from dataclasses import dataclass
from datetime import datetime

from .models import EvidenceEvent


@dataclass(slots=True)
class ConnectionView:
    interface: str
    protocol: str
    local_ip: str
    local_port: int
    remote_ip: str | None
    remote_port: int
    domain: str | None = None


class HostResolver:
    def __init__(self, socket_api: object | None = None, ttl_seconds: int = 86_400):
        self.socket_api = socket_api or socket
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, tuple[float, str | None]] = {}

    def resolve(self, ip: str | None) -> str | None:
        if not ip:
            return None
        cached = self._cache.get(ip)
        now = time.time()
        if cached and now - cached[0] <= self.ttl_seconds:
            return cached[1]

        try:
            hostname = self.socket_api.gethostbyaddr(ip)[0]
        except OSError:
            hostname = None
        self._cache[ip] = (now, hostname)
        return hostname


def build_evidence_event(
    connection: ConnectionView,
    observed_at: datetime,
    resolver: HostResolver,
) -> EvidenceEvent:
    domain = connection.domain or resolver.resolve(connection.remote_ip) or "N/A"
    source = "connection_hint" if connection.domain else "reverse_dns"
    return EvidenceEvent(
        observed_at=observed_at,
        interface=connection.interface,
        protocol=connection.protocol,
        local_ip=connection.local_ip,
        local_port=connection.local_port,
        remote_ip=connection.remote_ip or "N/A",
        remote_port=connection.remote_port,
        domain=domain,
        source=source,
    )

