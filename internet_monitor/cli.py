from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="internet-monitor")
    parser.add_argument("-m", "--menu", action="store_true", help="Open interactive menu mode")
    parser.add_argument("--iface", help="Filter by interface")
    parser.add_argument("--from", dest="from_time", help="Start datetime in ISO-8601 format")
    parser.add_argument("--to", dest="to_time", help="End datetime in ISO-8601 format")
    parser.add_argument("--export", choices=["json", "csv"], help="Export report format")
    parser.add_argument("--summary", action="store_true", help="Force summary mode")
    parser.add_argument("--reset-db", action="store_true", help="Reset the database")
    parser.add_argument("--service", action="store_true", help="Run collector service loop")
    parser.add_argument("--db-path", help="Override database path")
    parser.add_argument("--config", help="Path to config yaml")
    return parser


def parse_time_window(args: argparse.Namespace, now: datetime | None = None) -> tuple[datetime, datetime]:
    now = now or datetime.now().astimezone()
    if args.from_time:
        start = datetime.fromisoformat(args.from_time)
    else:
        start = now - timedelta(hours=1)

    if args.to_time:
        end = datetime.fromisoformat(args.to_time)
    else:
        end = now

    return start, end


@dataclass(slots=True)
class MenuSelections:
    report_type: str
    interface: str | None
    start: datetime
    end: datetime


def prompt_menu_selections(
    available_interfaces: list[str],
    now: datetime | None = None,
    input_fn=input,
) -> MenuSelections:
    now = now or datetime.now().astimezone()
    default_start = now - timedelta(hours=1)

    report_choice = input_fn(
        "Report type [overview/interface/evidence] (default: overview): "
    ).strip()
    report_type = report_choice or "overview"

    interface_choice = input_fn(
        f"Interface ({', '.join(available_interfaces) or 'all'}) (default: all): "
    ).strip()
    interface = interface_choice or None

    start_choice = input_fn(
        f"Start datetime ISO-8601 (default: {default_start.isoformat()}): "
    ).strip()
    end_choice = input_fn(f"End datetime ISO-8601 (default: {now.isoformat()}): ").strip()

    start = datetime.fromisoformat(start_choice) if start_choice else default_start
    end = datetime.fromisoformat(end_choice) if end_choice else now

    return MenuSelections(
        report_type=report_type,
        interface=interface,
        start=start,
        end=end,
    )
