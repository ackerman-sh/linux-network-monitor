from __future__ import annotations

import socket
from collections.abc import Mapping
from datetime import datetime

from .models import InterfaceSample


def _extract_ip_addresses(addresses: list[object]) -> tuple[str | None, str | None]:
    ipv4 = None
    ipv6 = None
    for address in addresses:
        family = getattr(address, "family", None)
        value = getattr(address, "address", None)
        if family == socket.AF_INET and value and ipv4 is None:
            ipv4 = value
        elif family == socket.AF_INET6 and value and ipv6 is None:
            ipv6 = value.split("%", 1)[0]
    return ipv4, ipv6


def build_interface_samples(
    counters: Mapping[str, object],
    stats: Mapping[str, object],
    addrs: Mapping[str, list[object]],
    sampled_at: datetime,
    previous: Mapping[str, object] | None = None,
) -> list[InterfaceSample]:
    previous = previous or {}
    samples: list[InterfaceSample] = []

    for interface in sorted(counters):
        stat = stats.get(interface)
        if not getattr(stat, "isup", False):
            continue

        counter = counters[interface]
        rx_bytes = int(getattr(counter, "bytes_recv", 0))
        tx_bytes = int(getattr(counter, "bytes_sent", 0))
        prev = previous.get(interface)
        interval_seconds = 0.0
        if prev is not None:
            interval_seconds = max(
                (sampled_at - getattr(prev, "sampled_at")).total_seconds(),
                0.0,
            )

        rx_rate = 0.0
        tx_rate = 0.0
        if interval_seconds > 0 and prev is not None:
            rx_delta = rx_bytes - int(getattr(prev, "rx_bytes", rx_bytes))
            tx_delta = tx_bytes - int(getattr(prev, "tx_bytes", tx_bytes))
            if rx_delta >= 0:
                rx_rate = rx_delta / interval_seconds
            if tx_delta >= 0:
                tx_rate = tx_delta / interval_seconds

        ipv4, ipv6 = _extract_ip_addresses(addrs.get(interface, []))
        samples.append(
            InterfaceSample(
                sampled_at=sampled_at,
                interface=interface,
                is_up=True,
                ipv4=ipv4,
                ipv6=ipv6,
                rx_bytes=rx_bytes,
                tx_bytes=tx_bytes,
                rx_rate_bps=rx_rate,
                tx_rate_bps=tx_rate,
            )
        )

    return samples

