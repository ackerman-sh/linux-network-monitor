# Linux Network Monitor

**A live terminal dashboard with a history you can query after a traffic spike.**

## Why I built it

A live speed meter tells me what’s happening right now. By the time I notice a large transfer, the connection may already be gone. I wanted to look back at a specific time window, compare upload and download totals, and see which connections were active.

## Investigate a spike

Suppose your laptop used more data than expected during a meeting. With the collector running during that period, open `internet-monitor -m`, select the time window and interface, then review the totals and connection history. Export the report as CSV or JSON if you want to compare it with another day.

| Question | How the monitor answers it |
| --- | --- |
| How much data moved? | It samples Linux network counters and adds the positive changes between consecutive readings for each interface. |
| Which connections were visible? | It records remote IP addresses and attempts reverse DNS lookups. Unresolved names appear as `N/A`. |
| What can I conclude? | The counters measure interface traffic. A domain appearing during a spike is a clue. The monitor cannot attribute a specific byte count to that domain. |

The collector stores samples in SQLite and can run as a systemd service. It reads counters and connection metadata without capturing packet contents.

[Installation](#installation) · [CLI reference](#cli-reference) · [Database maintenance](#database-maintenance)

## Main Behavior

### Live dashboard

Run:

```bash
internet-monitor
```

This opens the full-screen Rich operator dashboard and shows:

- active interfaces
- download
- upload
- total usage
- current bandwidth
- interface activity
- recent domain / IP evidence
- DB size
- service state

### Interactive menu

Run:

```bash
internet-monitor -m
```

This opens the report menu and lets you:

- view historical usage overview
- view interface-wise usage
- view domain / IP evidence
- export reports as JSON or CSV
- reset the database

Defaults:

- date/time window: last 1 hour
- interface: all interfaces
- report type: overview

### Background service

The collector runs continuously through:

```bash
internet-monitor.service
```

Useful commands:

```bash
systemctl status internet-monitor.service --no-pager
journalctl -u internet-monitor.service -f
systemctl restart internet-monitor.service
```

## Installation

Install into:

- app files: `/opt/internet-monitor`
- executable: `/usr/local/bin/internet-monitor`
- service: `/etc/systemd/system/internet-monitor.service`

Install with:

```bash
cd linux-network-monitor
sudo bash scripts/install.sh
```

The installer:

- copies the project into `/opt/internet-monitor`
- installs the wrapper executable into `/usr/local/bin`
- installs and enables the `systemd` service
- preserves runtime `database/` and `logs/` on reinstall

## Project Structure

```text
internet-monitor/
├── README.md
├── monitor.py
├── pytest.ini
├── requirements.txt
├── internet_monitor/
│   ├── __init__.py
│   ├── cli.py
│   ├── collector.py
│   ├── config.py
│   ├── evidence.py
│   ├── interfaces.py
│   ├── main.py
│   ├── models.py
│   ├── reports.py
│   ├── storage.py
│   └── ui.py
├── scripts/
│   ├── install.sh
│   └── internet-monitor
├── systemd/
│   └── internet-monitor.service
└── tests/
    ├── test_cli.py
    ├── test_evidence.py
    ├── test_interfaces.py
    ├── test_storage_reports.py
    └── test_ui.py
```

## File and Module Explanation

### Top level

- [monitor.py](./monitor.py)
  - tiny entrypoint
  - forwards execution into `internet_monitor.main`

- [requirements.txt](./requirements.txt)
  - runtime dependencies
  - currently `psutil`, `rich`, and `PyYAML`

- [pytest.ini](./pytest.ini)
  - makes local package imports work cleanly under `pytest`

### Core package

- [internet_monitor/main.py](./internet_monitor/main.py)
  - main CLI controller
  - parses arguments
  - loads config
  - opens the database
  - starts service mode with `--service`
  - runs the live dashboard by default
  - runs menu/report mode with `-m`

- [internet_monitor/collector.py](./internet_monitor/collector.py)
  - background collector service
  - samples interface counters
  - scans active connections
  - generates evidence events
  - handles DB rotation when size exceeds limit
  - builds live summary snapshots used by the dashboard

- [internet_monitor/storage.py](./internet_monitor/storage.py)
  - SQLite layer
  - creates schema
  - inserts interface samples and evidence rows
  - fetches time-windowed data
  - resets the DB
  - rebuilds the DB while preserving only recent records
  - exports JSON and CSV

- [internet_monitor/reports.py](./internet_monitor/reports.py)
  - reporting logic
  - computes usage totals from interface counter deltas
  - combines usage with evidence events for report output

- [internet_monitor/ui.py](./internet_monitor/ui.py)
  - full Rich terminal presentation layer
  - builds the live operator dashboard
  - builds report screens, menu screens, confirmation screens, and tables
  - formats bytes and export filenames

- [internet_monitor/models.py](./internet_monitor/models.py)
  - shared dataclasses
  - defines the shape of interface samples, evidence events, reports, summary snapshots, and config

- [internet_monitor/interfaces.py](./internet_monitor/interfaces.py)
  - converts raw `psutil` interface data into normalized `InterfaceSample` rows
  - computes per-interface RX/TX rate
  - extracts IPv4 and IPv6 addresses

- [internet_monitor/evidence.py](./internet_monitor/evidence.py)
  - domain / IP evidence helpers
  - holds the reverse-DNS cache
  - converts connection views into stored evidence rows

- [internet_monitor/cli.py](./internet_monitor/cli.py)
  - CLI parser
  - menu default-selection helpers
  - time window parsing

- [internet_monitor/config.py](./internet_monitor/config.py)
  - loads optional YAML config
  - overlays file values on top of defaults

### Packaging and service

- [scripts/install.sh](./scripts/install.sh)
  - installs the project into `/opt/internet-monitor`
  - installs `/usr/local/bin/internet-monitor`
  - installs the `systemd` unit
  - enables and starts the service

- [scripts/internet-monitor](./scripts/internet-monitor)
  - wrapper executable
  - runs:

```bash
python3 /opt/internet-monitor/monitor.py "$@"
```

- [systemd/internet-monitor.service](./systemd/internet-monitor.service)
  - background service definition
  - starts the collector using:

```bash
/usr/local/bin/internet-monitor --service
```

### Tests

- [tests/test_cli.py](./tests/test_cli.py)
  - CLI parsing and menu default tests

- [tests/test_interfaces.py](./tests/test_interfaces.py)
  - interface sampling and rate-calculation tests

- [tests/test_evidence.py](./tests/test_evidence.py)
  - reverse DNS cache and `N/A` behavior tests

- [tests/test_storage_reports.py](./tests/test_storage_reports.py)
  - schema, DB rebuild/reset, and report aggregation tests

- [tests/test_ui.py](./tests/test_ui.py)
  - dashboard and menu rendering tests

## Runtime Flow

### Service flow

1. `systemd` starts `internet-monitor.service`
2. the service runs `/usr/local/bin/internet-monitor --service`
3. the wrapper runs `python3 /opt/internet-monitor/monitor.py`
4. `CollectorService.run_forever()` starts the collection loop
5. interface samples are written into SQLite
6. connection evidence rows are written into SQLite

### Dashboard flow

1. run `internet-monitor`
2. the app loads the DB and config
3. it builds a `SummarySnapshot`
4. Rich `Live` renders the operator dashboard
5. the screen updates in place instead of clearing and repainting hard each cycle

### Menu/report flow

1. run `internet-monitor -m`
2. choose a report action
3. choose or accept filter defaults
4. `ReportService` queries and aggregates stored data
5. Rich renders the historical report screen
6. export optionally writes JSON or CSV

## Database Schema

The SQLite DB contains:

- `service_runs`
- `interface_samples`
- `evidence_events`
- `meta`

### `interface_samples`

Stores:

- timestamp
- interface name
- up/down state
- IPv4 / IPv6
- RX bytes
- TX bytes
- RX rate
- TX rate

### `evidence_events`

Stores:

- timestamp
- interface
- protocol
- local IP / port
- remote IP / port
- domain
- evidence source

## Database Maintenance

The DB path defaults to:

```text
/opt/internet-monitor/database/traffic.db
```

Behavior:

- on startup, the service checks DB size
- if DB size is over `100 MB`, it rebuilds the DB
- rebuild keeps only the last `3 days` of records
- menu mode also supports full DB reset

Reset options:

```bash
internet-monitor --reset-db
```

or use the reset option in `internet-monitor -m`

## Config

Optional config file:

```text
/opt/internet-monitor/config.yaml
```

Supported values include:

```yaml
refresh_seconds: 3
evidence_seconds: 5
db_path: /opt/internet-monitor/database/traffic.db
log_path: /opt/internet-monitor/logs/internet-monitor.log
max_db_size_mb: 100
retain_days_on_rebuild: 3
reverse_dns_ttl_seconds: 86400
```

## CLI Reference

```bash
internet-monitor
internet-monitor -m
internet-monitor --iface wlan0
internet-monitor --from 2026-07-07T09:00:00+00:00
internet-monitor --to 2026-07-07T10:30:00+00:00
internet-monitor --export json
internet-monitor --export csv
internet-monitor --reset-db
internet-monitor --service
```

## Design Choices

- no packet capture
- no deep TLS inspection
- no process tracking
- best-effort domain attribution only
- interface totals are the authoritative usage numbers
- domain/IP evidence is supporting proof, not exact per-domain byte accounting

## Development

Run tests:

```bash
pytest -q
```

Compile-check:

```bash
python3 -m compileall internet_monitor monitor.py
```

## Current Status

This project has been:

- implemented
- tested
- installed through `systemd`
- exposed as `/usr/local/bin/internet-monitor`
- smoke-tested with real data collection

Service name:

```text
internet-monitor.service
```
