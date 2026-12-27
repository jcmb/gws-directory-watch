"""CLI argument parsing tests."""

from gws_directory_watch.cli import build_parser


def test_config_after_subcommand():
    parser = build_parser()
    args = parser.parse_args(["run", "--config", "my.yaml", "--dry-run"])
    assert args.config == "my.yaml"
    assert args.dry_run is True


def test_config_before_subcommand():
    parser = build_parser()
    args = parser.parse_args(["--config", "my.yaml", "run", "--dry-run"])
    assert args.config == "my.yaml"
    assert args.dry_run is True
