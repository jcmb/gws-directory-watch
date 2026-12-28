# gws-directory-watch

CLI that snapshots a corporate directory, detects **user adds and removes**, and sends an **email digest over SMTP**.

## Directory backends

| Backend | How | Notes |
| --- | --- | --- |
| **people** (default) | Google People API + OAuth scope `directory.readonly` | No Admin SDK. OAuth user can be any account that can see the org directory; mail is separate (SMTP). |
| **ldap** | LDAP/LDAPS | Optional alternative |

## Requirements

- Python 3.11+
- For **people**: People API enabled on the GCP project; Desktop OAuth client; Workspace user for login
- SMTP relay for digests (default: `smtp.trimble.com:25`, unencrypted)

## Install (local)

```bash
cd /Users/gkirk/Documents/GitHub/gws-directory-watch
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## OAuth setup (people backend)

1. Enable **People API** on the GCP project that owns the OAuth client.
2. Put the Desktop client JSON at `secrets/client_secret.json`.
3. Consent screen should include scope: `https://www.googleapis.com/auth/directory.readonly`
4. Domain admin must allow directory profile/contact sharing for the API to return people.
5. Configure `config.yaml`, then sign in (use the directory-capable account — not necessarily the SMTP sender):

```bash
gws-directory-watch login --config config.yaml
```

## Usage

```bash
gws-directory-watch login --config config.yaml
gws-directory-watch test-smtp --config config.yaml
gws-directory-watch test-smtp --config config.yaml --to you@example.com --dry-run
gws-directory-watch run --config config.yaml --dry-run
gws-directory-watch run --config config.yaml
gws-directory-watch version
```

First successful `run` baselines the directory (no digest). Later runs email on adds, removes, title changes, and manager changes (unless `reporters.email.only_on_changes` is false).

If a run fails (expired/missing OAuth secrets, API errors, etc.), an **error alert email** is sent when `reporters.email.on_error` is true (default).

Manager comes from People API `relations` (`type=manager`) — the same reporting link Cloud Search uses for org chart. Digests show **old → new** manager on changes, and include the last-known manager when someone is **removed** (for future communication-matrix updates).

## Deploy with systemd (daily)

On a Linux host with systemd, install under `/opt/gws-directory-watch` and enable a daily timer (07:00 local, with a short random delay).

**Prerequisite (Debian/Ubuntu):** venv support must be installed first:

```bash
sudo apt update
sudo apt install -y python3-venv
# If apt names a versioned package (e.g. python3.14-venv), install that too:
# sudo apt install -y python3.14-venv
```

Then:

```bash
sudo ./deploy/install-systemd.sh
```

Optional overrides:

```bash
sudo INSTALL_ROOT=/opt/gws-directory-watch APP_USER=gwsdirwatch ./deploy/install-systemd.sh
```

What the install script does:

- Creates system user `gwsdirwatch` (if missing)
- Syncs the app to `INSTALL_ROOT`, creates a venv, installs the package
- Installs `gws-directory-watch.service` (oneshot) and `gws-directory-watch.timer`
- Enables and starts the timer

After install:

1. Place `secrets/client_secret.json` on the server (and complete `login` once as the service user, or copy `secrets/token.json`).
2. Edit `/opt/gws-directory-watch/config.yaml`.
3. Manual test:

```bash
sudo systemctl start gws-directory-watch.service
sudo journalctl -u gws-directory-watch.service -n 50 --no-pager
```

4. Confirm the schedule:

```bash
systemctl status gws-directory-watch.timer
systemctl list-timers gws-directory-watch.timer
```

Unit files live in [`deploy/`](deploy/). Change the hour in `deploy/gws-directory-watch.timer` (`OnCalendar=`) and re-run the install script (or copy the units and `daemon-reload`) if you need a different time.

Useful commands:

```bash
sudo systemctl stop gws-directory-watch.timer      # pause schedule
sudo systemctl disable gws-directory-watch.timer   # do not start on boot
sudo systemctl start gws-directory-watch.service   # run once now
```

## Tests

```bash
pytest
```
