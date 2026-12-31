from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class InterfaceSample:
    sampled_at: datetime
    interface: str
    is_up: bool
    ipv4: str | None
    ipv6: str | None
    rx_bytes: int
    tx_bytes: int
    rx_rate_bps: float
    tx_rate_bps: float


@dataclass(slots=True)
class EvidenceEvent:
    observed_at: datetime
    interface: str
    protocol: str
    local_ip: str
    local_port: int
    remote_ip: str
    remote_port: int
    domain: str
    source: str


@dataclass(slots=True)
class ReportFilters:
    start: datetime
    end: datetime
    interface: str | None = None


@dataclass(slots=True)
class InterfaceUsage:
    download_bytes: int = 0
    upload_bytes: int = 0

    @property
    def total_bytes(self) -> int:
        return self.download_bytes + self.upload_bytes


@dataclass(slots=True)
class UsageReport:
    download_bytes: int
    upload_bytes: int
    interfaces: dict[str, InterfaceUsage] = field(default_factory=dict)
    evidence: list[EvidenceEvent] = field(default_factory=list)

    @property
    def total_bytes(self) -> int:
        return self.download_bytes + self.upload_bytes


@dataclass(slots=True)
class SummarySnapshot:
    active_interfaces: list[str]
    report: UsageReport
    current_rates: dict[str, tuple[float, float]]
    db_size_mb: float
    service_mode: str


@dataclass(slots=True)
class AppConfig:
    refresh_seconds: int = 3
    evidence_seconds: int = 5
    db_path: str = "/opt/internet-monitor/database/traffic.db"
    log_path: str = "/opt/internet-monitor/logs/internet-monitor.log"
    max_db_size_mb: int = 100
    retain_days_on_rebuild: int = 3
    reverse_dns_ttl_seconds: int = 86_400

