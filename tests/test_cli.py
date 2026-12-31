from datetime import datetime, timezone

from internet_monitor.cli import MenuSelections, build_parser, parse_time_window, prompt_menu_selections


def test_parse_time_window_defaults_to_last_hour_for_today():
    parser = build_parser()
    args = parser.parse_args(["-m"])

    start, end = parse_time_window(args, now=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc))

    assert end == datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc)
    assert start == datetime(2026, 7, 7, 11, 0, tzinfo=timezone.utc)


def test_parse_time_window_honors_explicit_range():
    parser = build_parser()
    args = parser.parse_args(["--from", "2026-07-07T09:00:00+00:00", "--to", "2026-07-07T10:30:00+00:00"])

    start, end = parse_time_window(args, now=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc))

    assert start == datetime(2026, 7, 7, 9, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 7, 7, 10, 30, tzinfo=timezone.utc)


def test_prompt_menu_selections_uses_defaults_when_user_presses_enter():
    answers = iter(["", "", "", ""])

    selections = prompt_menu_selections(
        available_interfaces=["wlan0", "lo"],
        now=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
        input_fn=lambda _: next(answers),
    )

    assert selections == MenuSelections(
        report_type="overview",
        interface=None,
        start=datetime(2026, 7, 7, 11, 0, tzinfo=timezone.utc),
        end=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )
