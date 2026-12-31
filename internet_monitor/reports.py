from __future__ import annotations

from collections import defaultdict

from .models import InterfaceUsage, ReportFilters, UsageReport
from .storage import DatabaseManager


class ReportService:
    def __init__(self, database: DatabaseManager):
        self.database = database

    def build_report(self, filters: ReportFilters) -> UsageReport:
        samples = self.database.fetch_usage_window(filters.start, filters.end, filters.interface)
        evidence = self.database.fetch_evidence_window(filters.start, filters.end, filters.interface)
        usage_by_interface: dict[str, InterfaceUsage] = defaultdict(InterfaceUsage)
        download_bytes = 0
        upload_bytes = 0
        previous_by_interface = {}

        for sample in samples:
            previous = previous_by_interface.get(sample.interface)
            if previous is not None:
                rx_delta = sample.rx_bytes - previous.rx_bytes
                tx_delta = sample.tx_bytes - previous.tx_bytes
                if rx_delta > 0:
                    usage_by_interface[sample.interface].download_bytes += rx_delta
                    download_bytes += rx_delta
                if tx_delta > 0:
                    usage_by_interface[sample.interface].upload_bytes += tx_delta
                    upload_bytes += tx_delta
            previous_by_interface[sample.interface] = sample

        return UsageReport(
            download_bytes=download_bytes,
            upload_bytes=upload_bytes,
            interfaces=dict(usage_by_interface),
            evidence=evidence,
        )

