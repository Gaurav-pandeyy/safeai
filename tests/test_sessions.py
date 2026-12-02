from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from wallet import sessions


def test_session_expires_at_24_hours_and_survives_startup(client, monkeypatch):
    issued_at = datetime(2026, 12, 2, tzinfo=UTC)
    current_time = issued_at
    monkeypatch.setattr(sessions, "now", lambda: current_time)

    credential = {"X-Sign-In-Credential": "o" * 40}
    sign_in = client.post("/sessions/operator", headers=credential)
    assert sign_in.status_code == 201
    assert sign_in.headers["Cache-Control"] == "no-store"
    payload = sign_in.json()
    expires_at = issued_at + timedelta(hours=24)
    assert datetime.fromisoformat(payload["expires_at"]) == expires_at
    session = {"Authorization": f"Bearer {payload['session_token']}"}

    from app import app

    with TestClient(app) as restarted_client:
        current_time = expires_at - timedelta(microseconds=1)
        assert restarted_client.post("/accounts", headers=session).status_code == 201
        current_time = expires_at
        assert restarted_client.post("/accounts", headers=session).status_code == 401


def test_session_role_and_sign_in_credentials(client, operator_headers, create_wallet):
    wallet = create_wallet()
    balance_url = f"/accounts/{wallet['account_id']}/balance"
    operator_credential = {"Authorization": f"Bearer {'o' * 40}"}
    owner_credential = {"Authorization": f"Bearer {wallet['owner_token']}"}
    owner_session = {"Authorization": f"Bearer {wallet['session_token']}"}

    assert client.post("/accounts", headers=operator_credential).status_code == 401
    assert client.get(balance_url, headers=owner_credential).status_code == 401
    assert client.post("/accounts", headers=owner_session).status_code == 403
    assert client.get(balance_url, headers=operator_headers).status_code == 403
