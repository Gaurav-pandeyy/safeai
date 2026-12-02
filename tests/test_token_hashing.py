import hashlib
import hmac

from wallet.database import database_connection, transaction


def expected_digest(token):
    return "hmac-sha256:" + hmac.digest(b"s" * 40, token.encode(), "sha256").hex()


def test_database_stores_keyed_owner_and_session_digests(create_wallet):
    wallet = create_wallet()

    with database_connection() as connection:
        owner = connection.execute(
            "SELECT token_hash FROM accounts WHERE id = ?", (wallet["account_id"],)
        ).fetchone()
        session = connection.execute(
            "SELECT token_hash FROM sessions WHERE account_id = ?", (wallet["account_id"],)
        ).fetchone()

    assert owner == (expected_digest(wallet["owner_token"]),)
    assert session == (expected_digest(wallet["session_token"]),)


def test_existing_owner_credential_upgrades_at_sign_in(client, create_wallet):
    wallet = create_wallet()
    account_id, token = wallet["account_id"], wallet["owner_token"]
    with transaction() as connection:
        connection.execute(
            "UPDATE accounts SET token_hash = ? WHERE id = ?",
            (hashlib.sha256(token.encode()).hexdigest(), account_id),
        )

    result = client.post(
        f"/sessions/owner/{account_id}", headers={"X-Sign-In-Credential": token}
    )
    assert result.status_code == 201

    with database_connection() as connection:
        stored = connection.execute(
            "SELECT token_hash FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
    assert stored == (expected_digest(token),)
