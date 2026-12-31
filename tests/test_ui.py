from datetime import datetime, timezone

from rich.console import Console

from internet_monitor.cli import MenuSelections
from internet_monitor.models import EvidenceEvent, InterfaceUsage, SummarySnapshot, UsageReport
from internet_monitor.ui import (
    build_dashboard_layout,
    build_menu_screen,
    render_live_summary,
)


def _make_snapshot() -> SummarySnapshot:
    return SummarySnapshot(
        active_interfaces=["lo", "wlan0"],
        report=UsageReport(
            download_bytes=1024,
            upload_bytes=512,
            interfaces={
                "wlan0": InterfaceUsage(download_bytes=900, upload_bytes=450),
                "lo": InterfaceUsage(download_bytes=124, upload_bytes=62),
            },
            evidence=[
                EvidenceEvent(
                    observed_at=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
                    interface="wlan0",
                    protocol="tcp",
                    local_ip="192.168.1.20",
                    local_port=50000,
                    remote_ip="142.250.0.1",
                    remote_port=443,
                    domain="google.com",
                    source="reverse_dns",
                )
            ],
        ),
        current_rates={"wlan0": (128.0, 64.0), "lo": (16.0, 16.0)},
        db_size_mb=1.5,
        service_mode="service",
    )


def test_build_dashboard_layout_contains_operator_sections():
    console = Console(record=True, width=140)

    console.print(
        build_dashboard_layout(
            _make_snapshot(),
            refresh_seconds=3,
            now=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
        )
    )

    text = console.export_text()
    assert "INTERNET MONITOR" in text
    assert "CURRENT BANDWIDTH" in text
    assert "INTERFACE ACTIVITY" in text
    assert "RECENT DOMAIN / IP EVIDENCE" in text
    assert "Ctrl+C Exit" in text


def test_render_live_summary_shows_colored_dashboard_labels():
    console = Console(record=True, width=140)

    render_live_summary(
        console,
        _make_snapshot(),
        refresh_seconds=3,
        now=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )

    text = console.export_text()
    assert "Download" in text
    assert "Upload" in text
    assert "Active Interfaces" in text
    assert "google.com" in text


def test_build_menu_screen_shows_options_and_defaults():
    console = Console(record=True, width=140)

    console.print(
        build_menu_screen(
            title="Historical Usage Overview",
            selections=MenuSelections(
                report_type="overview",
                interface=None,
                start=datetime(2026, 7, 7, 11, 0, tzinfo=timezone.utc),
                end=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
            ),
            available_interfaces=["lo", "wlan0"],
        )
    )

    text = console.export_text()
    assert "Historical Usage Overview" in text
    assert "Summary" in text
    assert "Reset database" in text
    assert "Default window" in text
    assert "all interfaces" in text
