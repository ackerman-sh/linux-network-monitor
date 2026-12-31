from __future__ import annotations

from datetime import datetime

from rich.align import Align
from rich.columns import Columns
from rich.console import Console, Group
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .cli import MenuSelections
from .models import EvidenceEvent, SummarySnapshot, UsageReport


def build_dashboard_layout(
    snapshot: SummarySnapshot,
    refresh_seconds: int,
    now: datetime | None = None,
) -> Layout:
    now = now or datetime.now().astimezone()
    layout = Layout(name="root")
    layout.split_column(
        Layout(_build_header(snapshot, refresh_seconds, now), name="header", size=3),
        Layout(name="body", ratio=1),
        Layout(_build_footer(), name="footer", size=3),
    )
    layout["body"].split_row(
        Layout(name="left", ratio=3),
        Layout(_build_evidence_panel(snapshot.report.evidence[:10]), name="right", ratio=4),
    )
    layout["left"].split_column(
        Layout(_build_metric_cards(snapshot), name="cards", size=15),
        Layout(_build_interface_panel(snapshot), name="interfaces", size=10),
    )
    return layout


def render_live_summary(
    console: Console,
    snapshot: SummarySnapshot,
    refresh_seconds: int = 3,
    now: datetime | None = None,
) -> None:
    console.print(build_dashboard_layout(snapshot, refresh_seconds=refresh_seconds, now=now))


def build_report_table(report: UsageReport) -> Table:
    table = Table(
        title="[bold bright_cyan]INTERFACE BREAKDOWN[/bold bright_cyan]",
        expand=True,
        border_style="bright_blue",
        header_style="bold white",
        row_styles=["", "dim"],
    )
    table.add_column("Interface", style="bold cyan")
    table.add_column("Download", justify="right", style="bright_cyan")
    table.add_column("Upload", justify="right", style="bright_magenta")
    table.add_column("Total", justify="right", style="bold green")
    for interface, usage in sorted(report.interfaces.items()):
        table.add_row(
            interface,
            format_bytes(usage.download_bytes),
            format_bytes(usage.upload_bytes),
            format_bytes(usage.total_bytes),
        )
    table.add_section()
    table.add_row(
        "ALL",
        format_bytes(report.download_bytes),
        format_bytes(report.upload_bytes),
        format_bytes(report.total_bytes),
        style="bold",
    )
    return table


def build_evidence_table(events: list[EvidenceEvent]) -> Table:
    table = Table(
        title="[bold bright_yellow]RECENT DOMAIN / IP EVIDENCE[/bold bright_yellow]",
        expand=True,
        border_style="bright_yellow",
        header_style="bold white",
        row_styles=["", "dim"],
    )
    table.add_column("Time", style="bright_white", no_wrap=True)
    table.add_column("Interface", style="bold cyan", no_wrap=True)
    table.add_column("Domain", overflow="ellipsis")
    table.add_column("IP", style="bright_blue")
    table.add_column("Port", justify="right", style="bright_white", no_wrap=True)
    for event in events:
        domain_style = "bright_cyan" if event.domain != "N/A" else "dim"
        ip_style = "bright_white" if event.remote_ip != "N/A" else "dim"
        table.add_row(
            event.observed_at.astimezone().strftime("%H:%M:%S"),
            f"[bold cyan]{event.interface}[/bold cyan]",
            f"[{domain_style}]{event.domain}[/{domain_style}]",
            f"[{ip_style}]{event.remote_ip}[/{ip_style}]",
            str(event.remote_port),
        )
    return table


def build_menu_screen(
    title: str,
    selections: MenuSelections,
    available_interfaces: list[str],
) -> Group:
    return Group(
        _build_menu_header(title),
        Columns(
            [
                _build_menu_options_panel(),
                _build_menu_defaults_panel(selections, available_interfaces),
            ],
            equal=True,
            expand=True,
        ),
        _build_footer("[bold white]Enter[/bold white] Accept defaults  •  [bold white]7[/bold white] Exit"),
    )


def build_report_screen(
    title: str,
    report: UsageReport,
    selections: MenuSelections,
    evidence_only: bool = False,
) -> Group:
    selected_interface = selections.interface or "all interfaces"
    window_text = (
        f"{selections.start.astimezone().strftime('%Y-%m-%d %H:%M')}  ->  "
        f"{selections.end.astimezone().strftime('%Y-%m-%d %H:%M')}"
    )
    summary = Columns(
        [
            _make_stat_card("Download", format_bytes(report.download_bytes), "selected window", "bright_cyan"),
            _make_stat_card("Upload", format_bytes(report.upload_bytes), "selected window", "bright_magenta"),
            _make_stat_card("Total", format_bytes(report.total_bytes), selected_interface, "green"),
        ],
        expand=True,
        equal=True,
    )
    body = build_evidence_table(report.evidence) if evidence_only else build_report_table(report)
    return Group(
        _build_menu_header(title),
        Panel(summary, border_style="bright_blue", padding=(0, 1), subtitle=window_text),
        body,
        _build_footer("[bold white]Enter[/bold white] Return to menu  •  [bold white]Ctrl+C[/bold white] Exit"),
    )


def build_confirmation_screen(title: str, message: str, danger: bool = False) -> Panel:
    border = "bright_red" if danger else "bright_yellow"
    return Panel(
        Align.center(Text(message, justify="center")),
        title=f"[bold]{title}[/bold]",
        border_style=border,
        padding=(1, 2),
    )


def format_bytes(value: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(value)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{value} B"


def export_filename(
    report_name: str,
    interface: str | None,
    now: datetime | None = None,
    suffix: str = "json",
) -> str:
    now = now or datetime.now().astimezone()
    interface_name = interface or "all"
    return f"{report_name}-{interface_name}-{now.strftime('%Y%m%d-%H%M%S')}.{suffix}"


def _build_header(snapshot: SummarySnapshot, refresh_seconds: int, now: datetime) -> Panel:
    header_grid = Table.grid(expand=True)
    header_grid.add_column(ratio=3)
    header_grid.add_column(ratio=2, justify="center")
    header_grid.add_column(ratio=2, justify="right")
    service_style = "green" if snapshot.service_mode == "service" else "yellow"
    header_grid.add_row(
        "[bold white on blue] INTERNET MONITOR [/bold white on blue]",
        f"[bold bright_white]{now.strftime('%H:%M:%S %Z')}[/bold bright_white]",
        (
            f"[bold {service_style}]SERVICE {snapshot.service_mode.upper()}[/bold {service_style}]"
            f"   [bright_white]DB[/bright_white] [bold]{snapshot.db_size_mb:.2f} MB[/bold]"
            f"   [bright_white]REFRESH[/bright_white] [bold]{refresh_seconds}s[/bold]"
        ),
    )
    return Panel(header_grid, border_style="bright_blue", padding=(0, 1))


def _build_metric_cards(snapshot: SummarySnapshot) -> Group:
    bandwidth_parts = []
    for interface, (rx_rate, tx_rate) in sorted(snapshot.current_rates.items()):
        bandwidth_parts.append(
            f"{interface}: {format_bytes(int(rx_rate))}/s down • {format_bytes(int(tx_rate))}/s up"
        )
    active_interfaces = ", ".join(snapshot.active_interfaces) or "N/A"
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1)
    grid.add_column(ratio=1)
    grid.add_row(
        _make_stat_card("Download", format_bytes(snapshot.report.download_bytes), "traffic in", "bright_cyan"),
        _make_stat_card("Upload", format_bytes(snapshot.report.upload_bytes), "traffic out", "bright_magenta"),
    )
    grid.add_row(
        _make_stat_card("Total", format_bytes(snapshot.report.total_bytes), "combined", "green"),
        _make_stat_card(
            "Current Bandwidth",
            bandwidth_parts[0] if bandwidth_parts else "N/A",
            "CURRENT BANDWIDTH",
            "bright_yellow",
        ),
    )
    grid.add_row(
        _make_stat_card("Active Interfaces", active_interfaces, "live links", "bright_blue"),
        Panel("", border_style="bright_black"),
    )
    return Group(grid)


def _make_stat_card(title: str, value: str, subtitle: str, border_style: str) -> Panel:
    body = Text()
    body.append(f"{value}\n", style="bold white")
    body.append(subtitle, style="dim")
    return Panel(
        Align.left(body),
        title=f"[bold]{title}[/bold]",
        border_style=border_style,
        padding=(1, 1),
    )


def _build_interface_panel(snapshot: SummarySnapshot) -> Panel:
    table = Table(
        title="[bold bright_green]INTERFACE ACTIVITY[/bold bright_green]",
        expand=True,
        border_style="green",
        header_style="bold white",
        row_styles=["", "dim"],
    )
    table.add_column("Interface", style="bold cyan")
    table.add_column("Download", justify="right", style="bright_cyan")
    table.add_column("Upload", justify="right", style="bright_magenta")
    table.add_column("Total", justify="right", style="bold green")
    table.add_column("Rate", style="bright_yellow")
    for interface in sorted(snapshot.current_rates):
        usage = snapshot.report.interfaces.get(interface)
        rx_rate, tx_rate = snapshot.current_rates.get(interface, (0.0, 0.0))
        table.add_row(
            interface,
            format_bytes(usage.download_bytes if usage else 0),
            format_bytes(usage.upload_bytes if usage else 0),
            format_bytes(usage.total_bytes if usage else 0),
            f"{format_bytes(int(rx_rate))}/s ↓  {format_bytes(int(tx_rate))}/s ↑",
        )
    if not snapshot.current_rates:
        table.add_row("N/A", "0 B", "0 B", "0 B", "N/A")
    return Panel(table, border_style="green", padding=(0, 1))


def _build_evidence_panel(events: list[EvidenceEvent]) -> Panel:
    return Panel(build_evidence_table(events), border_style="bright_yellow", padding=(0, 1))


def _build_footer(text: str | None = None) -> Panel:
    footer_text = text or (
        "[bold white]Ctrl+C Exit[/bold white]  •  "
        "[bright_white]Run[/bright_white] [bold cyan]internet-monitor -m[/bold cyan] "
        "[bright_white]for reports[/bright_white]"
    )
    return Panel(Align.center(Text.from_markup(footer_text)), border_style="bright_black")


def _build_menu_header(title: str) -> Panel:
    return Panel(
        Align.center(Text.from_markup(f"[bold bright_white]{title}[/bold bright_white]")),
        title="[bold bright_blue]MENU[/bold bright_blue]",
        border_style="bright_blue",
        padding=(0, 1),
    )


def _build_menu_options_panel() -> Panel:
    options = Table.grid(padding=(0, 1))
    options.add_column(style="bold bright_white", justify="right")
    options.add_column(style="bright_cyan")
    options.add_row("1", "Summary")
    options.add_row("2", "Historical usage overview")
    options.add_row("3", "Interface-wise usage")
    options.add_row("4", "Domain/IP evidence log")
    options.add_row("5", "Export report")
    options.add_row("6", "Reset database")
    options.add_row("7", "Exit")
    return Panel(
        options,
        title="[bold bright_magenta]ACTIONS[/bold bright_magenta]",
        border_style="bright_magenta",
        padding=(1, 1),
    )


def _build_menu_defaults_panel(
    selections: MenuSelections,
    available_interfaces: list[str],
) -> Panel:
    interface_text = selections.interface or "all interfaces"
    defaults = Table.grid(padding=(0, 1))
    defaults.add_column(style="bold bright_white")
    defaults.add_column(style="bright_green")
    defaults.add_row("Report", selections.report_type)
    defaults.add_row("Interface", interface_text)
    defaults.add_row(
        "Default window",
        (
            f"{selections.start.astimezone().strftime('%Y-%m-%d %H:%M')} -> "
            f"{selections.end.astimezone().strftime('%Y-%m-%d %H:%M')}"
        ),
    )
    defaults.add_row("Known interfaces", ", ".join(available_interfaces) or "none yet")
    return Panel(
        defaults,
        title="[bold bright_green]CURRENT FILTERS[/bold bright_green]",
        border_style="green",
        padding=(1, 1),
    )
