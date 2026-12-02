def test_owner_can_read_balance_but_other_token_cannot(client, create_wallet):
    wallet = create_wallet()
    own = {"Authorization": f"Bearer {wallet['session_token']}"}
    assert client.get(f"/accounts/{wallet['account_id']}/balance", headers=own).json()["balance_paise"] == 0
    unrelated = create_wallet()
    other = {"Authorization": f"Bearer {unrelated['session_token']}"}
    assert client.get(f"/accounts/{wallet['account_id']}/balance", headers=other).status_code == 403


def test_operator_required_to_create_account(client):
    assert client.post("/accounts").status_code == 401
