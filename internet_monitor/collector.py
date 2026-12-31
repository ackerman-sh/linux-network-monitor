from __future__ import annotations

import signal
import socket
import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path

import psutil

from .evidence import ConnectionView, HostResolver, build_evidence_event
from .interfaces import build_interface_samples
from .models import AppConfig, ReportFilters, SummarySnapshot
from .reports import ReportService
from .storage import DatabaseManager


class CollectorService:
    def __init__(
        self,
        config: AppConfig,
        database: DatabaseManager,
        resolver: HostResolver | None = None,
        psutil_api: object | None = None,
        sleep_fn: Callable[[float], None] | None = None,
    ):
        self.config = config
        self.database = database
        self.resolver = resolver or HostResolver(ttl_seconds=config.reverse_dns_ttl_seconds)
        self.psutil_api = psutil_api or psutil
        self.sleep_fn = sleep_fn or time.sleep
        self._running = True
        self._last_evidence_at = 0.0
        self._previous_samples = {}

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self._stop)
        signal.signal(signal.SIGINT, self._stop)

    def _stop(self, _signum, _frame) -> None:
        self._running = False

    def prepare_database(self) -> None:
        self.database.initialize()
        if self.database.database_size_mb() > self.config.max_db_size_mb:
            keep_since = datetime.now().astimezone() - timedelta(days=self.config.retain_days_on_rebuild)
            self.database.rebuild_database(keep_since=keep_since)

    def collect_once(self) -> None:
        sampled_at = datetime.now().astimezone()
        counters = self.psutil_api.net_io_counters(pernic=True)
        stats = self.psutil_api.net_if_stats()
        addrs = self.psutil_api.net_if_addrs()
        samples = build_interface_samples(
            counters=counters,
            stats=stats,
            addrs=addrs,
            sampled_at=sampled_at,
            previous=self._previous_samples,
        )
        self.database.insert_interface_samples(samples)
        self._previous_samples = {sample.interface: sample for sample in samples}

        now_epoch = time.time()
        if now_epoch - self._last_evidence_at >= self.config.evidence_seconds:
            self.database.insert_evidence_events(self.collect_evidence(sampled_at))
            self._last_evidence_at = now_epoch

    def collect_evidence(self, observed_at: datetime) -> list:
        events = []
        for connection in self.psutil_api.net_connections(kind="inet"):
            if not getattr(connection, "raddr", None):
                continue
            local = getattr(connection, "laddr", ())
            remote = getattr(connection, "raddr", ())
            if not local or not remote:
                continue
            if local[0].startswith("127.") and remote[0].startswith("127."):
                continue
            interface = self._infer_interface(local[0])
            view = ConnectionView(
                interface=interface,
                protocol=self._sock_type_to_protocol(getattr(connection, "type", socket.SOCK_STREAM)),
                local_ip=local[0],
                local_port=local[1],
                remote_ip=remote[0],
                remote_port=remote[1],
            )
            events.append(build_evidence_event(view, observed_at=observed_at, resolver=self.resolver))
        return events

    def _infer_interface(self, local_ip: str) -> str:
        for name, addresses in self.psutil_api.net_if_addrs().items():
            for address in addresses:
                if getattr(address, "address", None) == local_ip:
                    return name
        return "unknown"

    @staticmethod
    def _sock_type_to_protocol(sock_type: int) -> str:
        if sock_type == socket.SOCK_DGRAM:
            return "udp"
        return "tcp"

    def run_forever(self) -> None:
        self.install_signal_handlers()
        self.prepare_database()
        while self._running:
            self.collect_once()
            self.sleep_fn(self.config.refresh_seconds)

    def build_summary_snapshot(self) -> SummarySnapshot:
        end = datetime.now().astimezone()
        start = end - timedelta(hours=1)
        report = ReportService(self.database).build_report(ReportFilters(start=start, end=end))
        current_rates = {}
        for sample in self.database.fetch_usage_window(start, end, None):
            current_rates[sample.interface] = (sample.rx_rate_bps, sample.tx_rate_bps)
        return SummarySnapshot(
            active_interfaces=sorted(current_rates),
            report=report,
            current_rates=current_rates,
            db_size_mb=self.database.database_size_mb(),
            service_mode="service",
        )

