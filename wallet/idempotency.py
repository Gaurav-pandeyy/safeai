import hashlib
import json

from fastapi import HTTPException


def request_fingerprint(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def claim_or_replay(connection, scope: str, key: str, fingerprint: str):
    claimed = connection.execute(
        "INSERT INTO idempotency_requests "
        "(scope, key, request_hash, response_status, response_body) "
        "VALUES (?, ?, ?, 0, '') ON CONFLICT (scope, key) DO NOTHING RETURNING key",
        (scope, key, fingerprint),
    ).fetchone()
    if claimed:
        return None
    saved = connection.execute(
        "SELECT request_hash, response_status, response_body FROM idempotency_requests "
        "WHERE scope = ? AND key = ?",
        (scope, key),
    ).fetchone()
    if saved[0] != fingerprint:
        raise HTTPException(status_code=409, detail="Idempotency key was already used for another request")
    return json.loads(saved[2])


def save_response(connection, scope: str, key: str, fingerprint: str, body: dict) -> None:
    connection.execute(
        "UPDATE idempotency_requests SET response_status = 200, response_body = ? "
        "WHERE scope = ? AND key = ? AND request_hash = ?",
        (json.dumps(body, separators=(",", ":")), scope, key, fingerprint),
    )
