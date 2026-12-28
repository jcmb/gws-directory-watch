"""Command-line entrypoint."""

from __future__ import annotations

import argparse
import sys

from gws_directory_watch import __version__
from gws_directory_watch.auth import OAUTH_SCOPES, run_oauth_login
from gws_directory_watch.config import load_config
from gws_directory_watch.diff import diff_users
from gws_directory_watch.directory import fetch_users
from gws_directory_watch.ldap_directory import check_ldap
from gws_directory_watch.mail import send_email
from gws_directory_watch.models import DiffResult
from gws_directory_watch.report.chat_webhook import ChatWebhookReporter
from gws_directory_watch.report.email_digest import EmailDigestReporter
from gws_directory_watch.report.error_email import notify_run_error
from gws_directory_watch.store import SnapshotStore


def _cmd_version(_: argparse.Namespace) -> int:
    print(__version__)
    return 0


def _cmd_init_db(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    db_path = cfg.resolve_path(cfg.sqlite_path)
    with SnapshotStore(db_path) as store:
        count = len(store.load_users())
    print(f"Initialized snapshot DB at {db_path} ({count} users)")
    return 0


def _cmd_login(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    if cfg.directory_backend != "people" or cfg.people is None:
        print(
            "error: login is only used when directory_backend is people "
            f"(current: {cfg.directory_backend})",
            file=sys.stderr,
        )
        return 1

    client_secrets = cfg.resolve_path(cfg.people.client_secrets_file)
    token_file = cfg.resolve_path(cfg.people.token_file)
    try:
        run_oauth_login(
            client_secrets_file=client_secrets,
            token_file=token_file,
            scopes=OAUTH_SCOPES,
            open_browser=not args.console,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"OAuth login complete. Token saved to {token_file}")
    print("Scope: https://www.googleapis.com/auth/directory.readonly")
    print("Sign in with the Workspace account that should read the directory.")
    print("Email digests still go out via SMTP (separate from this OAuth user).")
    return 0


def _cmd_check_ldap(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    ok, message = check_ldap(cfg)
    print(message)
    return 0 if ok else 1


def _cmd_test_smtp(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    if cfg.smtp is None:
        print(
            "error: config.smtp is required for test-smtp "
            "(add an smtp: section even if reporters.email.enabled is false)",
            file=sys.stderr,
        )
        return 1
    if not cfg.mail_from:
        print("error: config.mail_from is required for test-smtp", file=sys.stderr)
        return 1

    recipients = list(args.to) if args.to else list(cfg.recipients)
    if not recipients:
        print("error: no recipients (config.recipients or --to)", file=sys.stderr)
        return 1

    mode = "plain"
    if cfg.smtp.use_ssl:
        mode = "ssl"
    elif cfg.smtp.use_tls:
        mode = "starttls"

    subject = args.subject or "[GWS Directory] SMTP test"
    text_body = (
        "This is a test message from gws-directory-watch test-smtp.\n"
        f"Host: {cfg.smtp.host}:{cfg.smtp.port} ({mode})\n"
        f"From: {cfg.mail_from}\n"
        f"To: {', '.join(recipients)}\n"
    )
    html_body = (
        "<html><body>"
        "<p>This is a test message from <code>gws-directory-watch test-smtp</code>.</p>"
        f"<p>Host: {cfg.smtp.host}:{cfg.smtp.port} ({mode})<br/>"
        f"From: {cfg.mail_from}<br/>"
        f"To: {', '.join(recipients)}</p>"
        "</body></html>"
    )

    if args.dry_run:
        print(
            f"[dry-run] would SMTP {cfg.smtp.host}:{cfg.smtp.port} ({mode}) "
            f"from {cfg.mail_from} to {recipients}: {subject}"
        )
        print(text_body)
        return 0

    try:
        send_email(
            smtp=cfg.smtp,
            sender=cfg.mail_from,
            recipients=recipients,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"error: SMTP test failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"SMTP test sent via {cfg.smtp.host}:{cfg.smtp.port} ({mode}) "
        f"from {cfg.mail_from} to {', '.join(recipients)}"
    )
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    db_path = cfg.resolve_path(cfg.sqlite_path)

    with SnapshotStore(db_path) as store:
        run_id = store.start_run()
        try:
            previous = store.load_users()
            current = fetch_users(cfg)
            is_baseline = len(previous) == 0
            result = diff_users(previous, current, cfg.detect)
            # First run only snapshots; do not treat the full directory as "added".
            report_result = (
                DiffResult(
                    added=[],
                    removed=[],
                    title_changed=[],
                    manager_changed=[],
                )
                if is_baseline
                else result
            )

            if args.dry_run:
                if is_baseline:
                    print(
                        f"[dry-run] backend={cfg.directory_backend} "
                        f"fetched {len(current)} users; baseline (no digest)"
                    )
                else:
                    print(
                        f"[dry-run] backend={cfg.directory_backend} "
                        f"fetched {len(current)} users; "
                        f"added={len(result.added)} removed={len(result.removed)} "
                        f"title_changed={len(result.title_changed)} "
                        f"manager_changed={len(result.manager_changed)}"
                    )
            else:
                store.replace_users(current)

            reporters = []
            if cfg.reporters.email.enabled:
                assert cfg.smtp is not None
                assert cfg.mail_from is not None
                reporters.append(
                    EmailDigestReporter(
                        smtp=cfg.smtp,
                        sender=cfg.mail_from,
                        recipients=cfg.recipients,
                        only_on_changes=cfg.reporters.email.only_on_changes,
                        dry_run=args.dry_run,
                    )
                )
            if cfg.reporters.chat.enabled:
                reporters.append(
                    ChatWebhookReporter(
                        webhook_url=cfg.reporters.chat.webhook_url,
                        only_on_changes=True,
                        dry_run=args.dry_run,
                    )
                )

            for reporter in reporters:
                reporter.report(report_result)

            status = "dry_run" if args.dry_run else "ok"
            store.finish_run(
                run_id,
                user_count=len(current),
                added_count=0 if is_baseline else len(result.added),
                removed_count=0 if is_baseline else len(result.removed),
                title_changed_count=0 if is_baseline else len(result.title_changed),
                manager_changed_count=(
                    0 if is_baseline else len(result.manager_changed)
                ),
                status=status,
            )

            if is_baseline:
                print(
                    f"Done: users={len(current)} "
                    "(baseline snapshot established; no digest sent)"
                )
            else:
                print(
                    f"Done: users={len(current)} added={len(result.added)} "
                    f"removed={len(result.removed)} "
                    f"title_changed={len(result.title_changed)} "
                    f"manager_changed={len(result.manager_changed)}"
                )
                if not result.has_changes:
                    print("No directory membership changes.")
            return 0
        except Exception as exc:  # noqa: BLE001 - top-level CLI boundary
            store.finish_run(
                run_id,
                user_count=0,
                added_count=0,
                removed_count=0,
                title_changed_count=0,
                manager_changed_count=0,
                status="error",
                error=str(exc),
            )
            print(f"error: {exc}", file=sys.stderr)
            try:
                notify_run_error(cfg, exc, dry_run=args.dry_run)
            except Exception as mail_exc:  # noqa: BLE001
                print(
                    f"warning: failed to send error alert email: {mail_exc}",
                    file=sys.stderr,
                )
            return 1


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--config",
        default=argparse.SUPPRESS,
        help="Path to YAML config (default: config.yaml)",
    )

    parser = argparse.ArgumentParser(
        prog="gws-directory-watch",
        description="Watch corporate directory for user adds/removes",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to YAML config (default: config.yaml)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser(
        "run",
        parents=[common],
        help="Fetch directory, diff, report, and save snapshot",
    )
    run_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and diff without updating the snapshot or sending live reports",
    )
    run_p.set_defaults(func=_cmd_run)

    login_p = sub.add_parser(
        "login",
        parents=[common],
        help="OAuth login for People API directory.readonly",
    )
    login_p.add_argument(
        "--console",
        action="store_true",
        help="Use console/copy-paste OAuth instead of opening a browser",
    )
    login_p.set_defaults(func=_cmd_login)

    check_p = sub.add_parser(
        "check-ldap",
        parents=[common],
        help="Bind to LDAP and verify search works (directory_backend: ldap)",
    )
    check_p.set_defaults(func=_cmd_check_ldap)

    smtp_p = sub.add_parser(
        "test-smtp",
        parents=[common],
        help="Send a test email using configured SMTP settings",
    )
    smtp_p.add_argument(
        "--to",
        action="append",
        default=[],
        metavar="EMAIL",
        help="Override recipient (repeatable); default: config.recipients",
    )
    smtp_p.add_argument(
        "--subject",
        default=None,
        help='Subject line (default: "[GWS Directory] SMTP test")',
    )
    smtp_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be sent without connecting to SMTP",
    )
    smtp_p.set_defaults(func=_cmd_test_smtp)

    init_p = sub.add_parser(
        "init-db",
        parents=[common],
        help="Create the SQLite snapshot database",
    )
    init_p.set_defaults(func=_cmd_init_db)

    ver_p = sub.add_parser("version", help="Print version")
    ver_p.set_defaults(func=_cmd_version)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
