def test_owner_can_read_balance_but_other_token_cannot(client, create_wallet):
    wallet = create_wallet()
    own = {"Authorization": f"Bearer {wallet['session_token']}"}
    assert client.get(f"/accounts/{wallet['account_id']}/balance", headers=own).json()["balance_paise"] == 0
    unrelated = create_wallet()
    other = {"Authorization": f"Bearer {unrelated['session_token']}"}
    assert client.get(f"/accounts/{wallet['account_id']}/balance", headers=other).status_code == 403


def test_operator_required_to_create_account(client):
    assert client.post("/accounts").status_code == 401



def test_close_wallet_preserves_ledger_and_blocks_money_movement(client, create_wallet, operator_headers):
    from wallet.database import database_connection

    wallet, target = create_wallet(), create_wallet()
    account_id = wallet["account_id"]
    url = f"/accounts/{account_id}"
    target_url = f"/accounts/{target['account_id']}"
    owner = {"Authorization": f"Bearer {wallet['session_token']}"}
    target_owner = {"Authorization": f"Bearer {target['session_token']}"}

    assert client.delete(url, headers=operator_headers).status_code == 403
    assert client.post(url + "/deposits", headers=operator_headers, json={"amount_paise": 100}).status_code == 200
    assert client.delete(url, headers=owner).status_code == 409
    assert client.post(
        url + "/transfers", headers=owner,
        json={"destination_account_id": target["account_id"], "amount_paise": 100},
    ).status_code == 200

    closed = client.delete(url, headers=owner)
    assert closed.status_code == 204 and closed.content == b""
    assert client.delete(url, headers=owner).status_code == 204
    assert client.get(url + "/balance", headers=owner).status_code == 404
    assert client.post(url + "/deposits", headers=operator_headers, json={"amount_paise": 1}).status_code == 404
    assert client.post(
        url + "/transfers", headers=owner,
        json={"destination_account_id": target["account_id"], "amount_paise": 1},
    ).status_code == 404
    assert client.post(
        target_url + "/transfers", headers=target_owner,
        json={"destination_account_id": account_id, "amount_paise": 1},
    ).status_code == 404
    assert client.get(target_url + "/balance", headers=target_owner).json()["balance_paise"] == 100
    assert client.post(
        f"/sessions/owner/{account_id}", headers={"X-Sign-In-Credential": wallet["owner_token"]},
    ).status_code == 401
    with database_connection() as connection:
        ledger_count = connection.execute(
            "SELECT COUNT(*) FROM ledger WHERE account_id = ?", (account_id,),
        ).fetchone()[0]
    assert ledger_count == 2
