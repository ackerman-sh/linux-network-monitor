from datetime import datetime, timezone

from internet_monitor.evidence import ConnectionView, HostResolver, build_evidence_event


class FakeSocketResolver:
    def __init__(self):
        self.calls = []

    def gethostbyaddr(self, ip):
        self.calls.append(ip)
        if ip == "142.250.0.1":
            return ("google.com", [], [])
        raise OSError("not found")


def test_host_resolver_caches_reverse_dns_results():
    socket_api = FakeSocketResolver()
    resolver = HostResolver(socket_api=socket_api)

    first = resolver.resolve("142.250.0.1")
    second = resolver.resolve("142.250.0.1")

    assert first == "google.com"
    assert second == "google.com"
    assert socket_api.calls == ["142.250.0.1"]


def test_build_evidence_event_uses_na_for_missing_domain():
    resolver = HostResolver(socket_api=FakeSocketResolver())
    connection = ConnectionView(
        interface="wlan0",
        protocol="tcp",
        local_ip="192.168.1.2",
        local_port=55000,
        remote_ip="1.1.1.1",
        remote_port=443,
        domain=None,
    )

    event = build_evidence_event(connection, observed_at=datetime(2026, 7, 7, tzinfo=timezone.utc), resolver=resolver)

    assert event.domain == "N/A"
    assert event.remote_ip == "1.1.1.1"
