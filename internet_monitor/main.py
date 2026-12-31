from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path

from rich.console import Console
from rich.live import Live

from .cli import build_parser, parse_time_window, prompt_menu_selections
from .collector import CollectorService
from .config import load_config
from .models import AppConfig, ReportFilters
from .reports import ReportService
from .storage import DatabaseManager
from .ui import (
    build_confirmation_screen,
    build_dashboard_layout,
    build_menu_screen,
    build_report_screen,
    export_filename,
)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_config(args.config)
    if args.db_path:
        config.db_path = args.db_path

    database = DatabaseManager(config.db_path)
    database.initialize()
    service = CollectorService(config, database)
    console = Console()

    if args.service:
        service.run_forever()
        return 0

    if args.reset_db:
        database.reset_database()
        console.print("Database reset complete.")
        return 0

    if args.menu:
        return run_menu(console, database, args)

    return show_summary(console, database, config)


def show_summary(console: Console, database: DatabaseManager, config: AppConfig) -> int:
    service = CollectorService(config, database)
    snapshot = service.build_summary_snapshot()
    next_refresh = 0.0
    try:
        with Live(
            build_dashboard_layout(snapshot, refresh_seconds=config.refresh_seconds),
            console=console,
            refresh_per_second=4,
            screen=True,
        ) as live:
            while True:
                now_monotonic = time.monotonic()
                now_wall = datetime.now().astimezone()
                if now_monotonic >= next_refresh:
                    snapshot = service.build_summary_snapshot()
                    next_refresh = now_monotonic + config.refresh_seconds
                live.update(
                    build_dashboard_layout(
                        snapshot,
                        refresh_seconds=config.refresh_seconds,
                        now=now_wall,
                    )
                )
                time.sleep(0.25)
    except KeyboardInterrupt:
        return 0


def run_menu(console: Console, database: DatabaseManager, args) -> int:
    report_service = ReportService(database)
    while True:
        now = datetime.now().astimezone()
        default_selections = prompt_menu_selections(
            available_interfaces=[],
            now=now,
            input_fn=lambda _prompt: "",
        )
        available_interfaces = sorted(
            {
                sample.interface
                for sample in database.fetch_usage_window(
                    now - timedelta(days=30),
                    now,
                    None,
                )
            }
        )
        console.clear()
        console.print(
            build_menu_screen(
                title="Operator Dashboard Reports",
                selections=default_selections,
                available_interfaces=available_interfaces,
            )
        )
        choice = input("Choose an option [1]: ").strip() or "1"
        if choice == "7":
            return 0
        if choice == "6":
            console.clear()
            console.print(
                build_confirmation_screen(
                    "Reset Database",
                    "Type RESET at the prompt to delete the current database and recreate it.",
                    danger=True,
                )
            )
            confirmation = input("Type RESET to recreate the database: ").strip()
            if confirmation == "RESET":
                database.reset_database()
                console.print("Database reset complete.")
            continue

        if args.from_time or args.to_time or args.iface:
            start, end = parse_time_window(args, now=now)
            interface = args.iface or None
            report_type = "overview"
        else:
            console.clear()
            console.print(
                build_menu_screen(
                    title="Choose Filters",
                    selections=default_selections,
                    available_interfaces=available_interfaces,
                )
            )
            selections = prompt_menu_selections(
                available_interfaces=available_interfaces,
                now=now,
            )
            start, end, interface, report_type = (
                selections.start,
                selections.end,
                selections.interface,
                selections.report_type,
            )

        report = report_service.build_report(ReportFilters(start=start, end=end, interface=interface))
        selections = selections if not (args.from_time or args.to_time or args.iface) else default_selections
        if args.from_time or args.to_time or args.iface:
            selections = type(default_selections)(
                report_type=report_type,
                interface=interface,
                start=start,
                end=end,
            )
        evidence_only = choice == "4" or report_type == "evidence"
        title = "Domain / IP Evidence" if evidence_only else "Historical Usage Overview"
        console.clear()
        console.print(
            build_report_screen(
                title=title,
                report=report,
                selections=selections,
                evidence_only=evidence_only,
            )
        )

        if choice == "5":
            export_format = args.export or (input("Export format [json/csv]: ").strip() or "json")
            rows = [
                {
                    "observed_at": event.observed_at.isoformat(),
                    "interface": event.interface,
                    "domain": event.domain,
                    "remote_ip": event.remote_ip,
                    "protocol": event.protocol,
                    "remote_port": event.remote_port,
                }
                for event in report.evidence
            ]
            if not rows:
                rows = [
                    {
                        "interface": name,
                        "download_bytes": usage.download_bytes,
                        "upload_bytes": usage.upload_bytes,
                        "total_bytes": usage.total_bytes,
                    }
                    for name, usage in report.interfaces.items()
                ]
            filename = export_filename("internet-monitor-report", interface, suffix=export_format)
            destination = Path.cwd() / filename
            if export_format == "csv":
                database.export_csv(rows, destination)
            else:
                database.export_json(rows, destination)
            console.print(f"Exported report to {destination}")

        if choice == "1":
            input("Press Enter to return to the menu...")
            continue

        input("Press Enter to return to the menu...")
    return 0
