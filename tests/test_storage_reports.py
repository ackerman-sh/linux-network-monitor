from datetime import datetime, timedelta, timezone

from internet_monitor.models import EvidenceEvent, InterfaceSample, ReportFilters
from internet_monitor.reports import ReportService
from internet_monitor.storage import DatabaseManager
from internet_monitor.collector import CollectorService
from internet_monitor.models import AppConfig


def test_database_manager_creates_schema_and_resets_database(tmp_path):
    db_path = tmp_path / "traffic.db"
    manager = DatabaseManager(db_path)

    manager.initialize()
    manager.insert_interface_samples(
        [
            InterfaceSample(
                sampled_at=datetime(2026, 7, 7, 10, 0, tzinfo=timezone.utc),
                interface="wlan0",
                is_up=True,
                ipv4="192.168.1.10",
                ipv6=None,
                rx_bytes=1_000,
                tx_bytes=300,
                rx_rate_bps=0.0,
                tx_rate_bps=0.0,
            )
        ]
    )

    manager.reset_database()
    summary = manager.fetch_usage_window(
        start=datetime(2026, 7, 7, 0, 0, tzinfo=timezone.utc),
        end=datetime(2026, 7, 8, 0, 0, tzinfo=timezone.utc),
        interface=None,
    )

    assert summary == []


def test_database_manager_rebuilds_and_keeps_last_three_days(tmp_path):
    db_path = tmp_path / "traffic.db"
    manager = DatabaseManager(db_path)
    manager.initialize()
    old_time = datetime(2026, 7, 1, tzinfo=timezone.utc)
    recent_time = datetime(2026, 7, 6, 23, 0, tzinfo=timezone.utc)

    manager.insert_interface_samples(
        [
            InterfaceSample(
                sampled_at=old_time,
                interface="wlan0",
                is_up=True,
                ipv4=None,
                ipv6=None,
                rx_bytes=1,
                tx_bytes=1,
                rx_rate_bps=0.0,
                tx_rate_bps=0.0,
            ),
            InterfaceSample(
                sampled_at=recent_time,
                interface="wlan0",
                is_up=True,
                ipv4=None,
                ipv6=None,
                rx_bytes=2,
                tx_bytes=2,
                rx_rate_bps=0.0,
                tx_rate_bps=0.0,
            ),
        ]
    )
    manager.insert_evidence_events(
        [
            EvidenceEvent(
                observed_at=old_time,
                interface="wlan0",
                protocol="tcp",
                local_ip="192.168.1.10",
                local_port=5000,
                remote_ip="8.8.8.8",
                remote_port=443,
                domain="dns.google",
                source="reverse_dns",
            ),
            EvidenceEvent(
                observed_at=recent_time,
                interface="wlan0",
                protocol="tcp",
                local_ip="192.168.1.10",
                local_port=5001,
                remote_ip="1.1.1.1",
                remote_port=443,
                domain="one.one.one.one",
                source="reverse_dns",
            ),
        ]
    )

    manager.rebuild_database(keep_since=datetime(2026, 7, 4, tzinfo=timezone.utc))

    usage_rows = manager.fetch_usage_window(
        start=datetime(2026, 7, 1, tzinfo=timezone.utc),
        end=datetime(2026, 7, 8, tzinfo=timezone.utc),
        interface=None,
    )
    evidence_rows = manager.fetch_evidence_window(
        start=datetime(2026, 7, 1, tzinfo=timezone.utc),
        end=datetime(2026, 7, 8, tzinfo=timezone.utc),
        interface=None,
    )

    assert len(usage_rows) == 1
    assert usage_rows[0].sampled_at == recent_time
    assert len(evidence_rows) == 1
    assert evidence_rows[0].remote_ip == "1.1.1.1"


def test_report_service_builds_totals_and_recent_evidence(tmp_path):
    db_path = tmp_path / "traffic.db"
    manager = DatabaseManager(db_path)
    manager.initialize()
    start = datetime(2026, 7, 7, 10, 0, tzinfo=timezone.utc)
    manager.insert_interface_samples(
        [
            InterfaceSample(
                sampled_at=start,
                interface="wlan0",
                is_up=True,
                ipv4=None,
                ipv6=None,
                rx_bytes=1_000,
                tx_bytes=500,
                rx_rate_bps=0.0,
                tx_rate_bps=0.0,
            ),
            InterfaceSample(
                sampled_at=start + timedelta(minutes=10),
                interface="wlan0",
                is_up=True,
                ipv4=None,
                ipv6=None,
                rx_bytes=1_900,
                tx_bytes=650,
                rx_rate_bps=1.5,
                tx_rate_bps=0.25,
            ),
        ]
    )
    manager.insert_evidence_events(
        [
            EvidenceEvent(
                observed_at=start + timedelta(minutes=5),
                interface="wlan0",
                protocol="tcp",
                local_ip="192.168.1.10",
                local_port=5000,
                remote_ip="142.250.0.1",
                remote_port=443,
                domain="google.com",
                source="reverse_dns",
            )
        ]
    )

    report = ReportService(manager).build_report(
        ReportFilters(
            start=start,
            end=start + timedelta(hours=1),
            interface="wlan0",
        )
    )

    assert report.download_bytes == 900
    assert report.upload_bytes == 150
    assert report.total_bytes == 1_050
    assert report.interfaces["wlan0"].download_bytes == 900
    assert report.evidence[0].domain == "google.com"


def test_collector_rebuilds_database_when_file_exceeds_threshold():
    calls = []

    class FakeDatabase:
        def initialize(self):
            calls.append("initialize")

        def database_size_mb(self):
            return 101

        def rebuild_database(self, keep_since):
            calls.append(("rebuild", keep_since))

    service = CollectorService(
        config=AppConfig(max_db_size_mb=100, retain_days_on_rebuild=3),
        database=FakeDatabase(),
    )

    service.prepare_database()

    assert calls[0] == "initialize"
    assert calls[1][0] == "rebuild"
