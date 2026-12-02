def test_operator_deposit_and_owner_balance(client, create_wallet, operator_headers):
    wallet = create_wallet()
    response = client.post(
        f"/accounts/{wallet['account_id']}/deposits",
        headers=operator_headers,
        json={"amount_paise": 500},
    )
    assert response.status_code == 200
    assert response.json()["balance_paise"] == 500


def test_invalid_deposit_rejected(client, create_wallet, operator_headers):
    wallet = create_wallet()
    response = client.post(
        f"/accounts/{wallet['account_id']}/deposits",
        headers=operator_headers,
        json={"amount_paise": 0},
    )
    assert response.status_code == 422
