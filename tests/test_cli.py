from coinglass_monitor.cli import build_argument_parser


def test_cli_supports_run_loop_command():
    parser = build_argument_parser()
    args = parser.parse_args(["run-loop", "--interval-seconds", "300", "--max-runs", "1", "--dry-run"])
    assert args.command == "run-loop"
    assert args.interval_seconds == 300
    assert args.max_runs == 1
    assert args.dry_run is True


def test_cli_run_loop_default_interval_is_fifteen_minutes():
    parser = build_argument_parser()
    args = parser.parse_args(["run-loop"])
    assert args.interval_seconds == 900
