"""Google OAuth (installed app) for People API directory.readonly."""

from __future__ import annotations

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Domain directory via People API (not Admin SDK).
OAUTH_SCOPES = (
    "https://www.googleapis.com/auth/directory.readonly",
)


def save_oauth_token(creds: Credentials, token_file: Path) -> None:
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(creds.to_json(), encoding="utf-8")
    try:
        token_file.chmod(0o600)
    except OSError:
        pass


def load_oauth_token(token_file: Path, scopes: tuple[str, ...] | list[str]) -> Credentials | None:
    if not token_file.is_file():
        return None
    return Credentials.from_authorized_user_file(str(token_file), scopes=list(scopes))


def run_oauth_login(
    *,
    client_secrets_file: Path,
    token_file: Path,
    scopes: tuple[str, ...] | list[str] = OAUTH_SCOPES,
    open_browser: bool = True,
) -> Credentials:
    if not client_secrets_file.is_file():
        raise FileNotFoundError(f"OAuth client secrets not found: {client_secrets_file}")

    flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets_file), scopes=list(scopes))
    if open_browser:
        creds = flow.run_local_server(port=0, prompt="consent")
    else:
        creds = flow.run_console()

    save_oauth_token(creds, token_file)
    return creds


def get_oauth_credentials(
    *,
    client_secrets_file: Path,
    token_file: Path,
    scopes: tuple[str, ...] | list[str] = OAUTH_SCOPES,
    interactive: bool = False,
) -> Credentials:
    creds = load_oauth_token(token_file, scopes)
    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        save_oauth_token(creds, token_file)
        return creds

    if not interactive:
        raise RuntimeError(
            f"No valid OAuth token at {token_file}. "
            "Run: gws-directory-watch login --config <config.yaml>"
        )

    return run_oauth_login(
        client_secrets_file=client_secrets_file,
        token_file=token_file,
        scopes=scopes,
    )
