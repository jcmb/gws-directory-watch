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


def test_test_smtp_args():
    parser = build_parser()
    args = parser.parse_args(
        ["test-smtp", "--config", "cfg.yaml", "--to", "a@x.com", "--to", "b@x.com", "--dry-run"]
    )
    assert args.config == "cfg.yaml"
    assert args.to == ["a@x.com", "b@x.com"]
    assert args.dry_run is True
