import pytest
from fastapi.testclient import TestClient

from wallet import configuration


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(configuration, "settings", configuration.Settings(
        operator_token="o" * 40,
        token_hash_salt="s" * 40,
        database_path=str(tmp_path / "test.db"),
        database_url="",
        session_store_url="",
        deployment_env="test",
    ))
    from app import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def operator_headers(client):
    sign_in = client.post("/sessions/operator", headers={"X-Sign-In-Credential": "o" * 40})
    assert sign_in.status_code == 201
    return {"Authorization": f"Bearer {sign_in.json()['session_token']}"}


@pytest.fixture
def create_wallet(client, operator_headers):
    def create():
        response = client.post("/accounts", headers=operator_headers)
        assert response.status_code == 201
        wallet = response.json()
        sign_in = client.post(
            f"/sessions/owner/{wallet['account_id']}",
            headers={"X-Sign-In-Credential": wallet["owner_token"]},
        )
        assert sign_in.status_code == 201
        return {**wallet, "session_token": sign_in.json()["session_token"]}

    return create
