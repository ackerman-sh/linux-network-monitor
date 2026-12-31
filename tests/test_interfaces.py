from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from internet_monitor.interfaces import build_interface_samples


def test_build_interface_samples_keeps_active_interfaces_and_computes_rates():
    now = datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc)
    previous_at = now - timedelta(seconds=3)
    counters = {
        "lo": SimpleNamespace(bytes_recv=100, bytes_sent=100),
        "wlan0": SimpleNamespace(bytes_recv=4_000, bytes_sent=1_000),
        "eth0": SimpleNamespace(bytes_recv=500, bytes_sent=200),
    }
    previous = {
        "lo": SimpleNamespace(rx_bytes=90, tx_bytes=90, sampled_at=previous_at),
        "wlan0": SimpleNamespace(rx_bytes=1_000, tx_bytes=400, sampled_at=previous_at),
        "eth0": SimpleNamespace(rx_bytes=700, tx_bytes=250, sampled_at=previous_at),
    }
    stats = {
        "lo": SimpleNamespace(isup=True),
        "wlan0": SimpleNamespace(isup=True),
        "eth0": SimpleNamespace(isup=False),
    }
    addrs = {
        "lo": [SimpleNamespace(family=2, address="127.0.0.1")],
        "wlan0": [SimpleNamespace(family=2, address="192.168.1.10")],
        "eth0": [SimpleNamespace(family=2, address="10.0.0.3")],
    }

    samples = build_interface_samples(
        counters=counters,
        stats=stats,
        addrs=addrs,
        sampled_at=now,
        previous=previous,
    )

    assert [sample.interface for sample in samples] == ["lo", "wlan0"]
    assert samples[1].rx_rate_bps == 1_000.0
    assert samples[1].tx_rate_bps == 200.0
    assert samples[1].ipv4 == "192.168.1.10"


def test_build_interface_samples_ignores_negative_counter_resets():
    now = datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc)
    previous_at = now - timedelta(seconds=5)
    counters = {"wlan0": SimpleNamespace(bytes_recv=200, bytes_sent=120)}
    previous = {
        "wlan0": SimpleNamespace(rx_bytes=500, tx_bytes=300, sampled_at=previous_at)
    }
    stats = {"wlan0": SimpleNamespace(isup=True)}
    addrs = {"wlan0": []}

    samples = build_interface_samples(
        counters=counters,
        stats=stats,
        addrs=addrs,
        sampled_at=now,
        previous=previous,
    )

    assert samples[0].rx_rate_bps == 0.0
    assert samples[0].tx_rate_bps == 0.0
