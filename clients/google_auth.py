"""Shared Google OAuth2 credential loader for Drive and YouTube."""

import json
import os
from pathlib import Path
from typing import List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]
YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def load_credentials(
    scopes: List[str],
    token_file_env: str,
    token_json_env: str,
    interactive: bool = False,
) -> Credentials:
    """Load and refresh Google OAuth2 credentials from env JSON or token file."""
    token_json = os.getenv(token_json_env, "").strip()
    token_file = os.getenv(token_file_env, "").strip()
    repo_root = Path(__file__).resolve().parent.parent
    creds: Optional[Credentials] = None

    token_path: Optional[Path] = None
    if token_file:
        cand = Path(token_file)
        if not cand.is_absolute() and not cand.exists() and (repo_root / cand).exists():
            cand = repo_root / cand
        token_path = cand

    if token_json:
        info = json.loads(token_json)
        eff_scopes = info.get("scopes") or scopes
        creds = Credentials.from_authorized_user_info(info, eff_scopes)
    elif token_path and token_path.exists():
        info = json.loads(token_path.read_text(encoding="utf-8"))
        eff_scopes = info.get("scopes") or scopes
        creds = Credentials.from_authorized_user_file(str(token_path), eff_scopes)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        if token_path and not token_json:
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(creds.to_json(), encoding="utf-8")
        return creds

    if creds and creds.valid:
        return creds

    if not interactive:
        raise RuntimeError(
            f"Missing or invalid Google credentials ({token_file_env} / {token_json_env}). "
            "Run `python auth_setup.py` locally first."
        )

    client_secrets = os.getenv("GOOGLE_CLIENT_SECRETS_FILE", "client_secret.json")
    if not Path(client_secrets).exists():
        raise FileNotFoundError(
            f"Google OAuth client secrets file not found: {client_secrets}"
        )

    flow = InstalledAppFlow.from_client_secrets_file(client_secrets, scopes)
    creds = flow.run_local_server(port=0)

    if token_file:
        Path(token_file).parent.mkdir(parents=True, exist_ok=True)
        Path(token_file).write_text(creds.to_json(), encoding="utf-8")

    return creds
