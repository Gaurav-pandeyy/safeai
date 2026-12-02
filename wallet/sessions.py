import secrets
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel

from wallet import configuration, valkey_sessions
from wallet.database import database_connection, transaction
from wallet.token_hashing import legacy_token_digest, token_digest

SESSION_LIFETIME = timedelta(hours=24)


class SessionResponse(BaseModel):
    session_token: str
    expires_at: datetime


def now() -> datetime:
    return datetime.now(UTC)


def issue_session(account_id: str | None = None) -> SessionResponse:
    issued_at = now()
    expires_at = issued_at + SESSION_LIFETIME
    token = secrets.token_urlsafe(32)
    if configuration.settings.session_store_url:
        valkey_sessions.store_session(token_digest(token), account_id, expires_at)
        return SessionResponse(session_token=token, expires_at=expires_at)

    with transaction() as connection:
        connection.execute(
            "DELETE FROM sessions WHERE expires_at <= ?", (issued_at.isoformat(timespec="microseconds"),)
        )
        connection.execute(
            "INSERT INTO sessions (token_hash, account_id, expires_at) VALUES (?, ?, ?)",
            (token_digest(token), account_id, expires_at.isoformat(timespec="microseconds")),
        )
    return SessionResponse(session_token=token, expires_at=expires_at)


def find_active_session(token: str):
    if configuration.settings.session_store_url:
        return valkey_sessions.load_session(token_digest(token))
    with database_connection() as connection:
        session = connection.execute(
            "SELECT account_id FROM sessions WHERE token_hash IN (?, ?) AND expires_at > ?",
            (token_digest(token), legacy_token_digest(token), now().isoformat(timespec="microseconds")),
        ).fetchone()
    return session
