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


def test_idempotent_deposit_replays_original_result(client, create_wallet, operator_headers):
    wallet = create_wallet()
    url = f"/accounts/{wallet['account_id']}/deposits"
    headers = {**operator_headers, "Idempotency-Key": "deposit-once"}
    first = client.post(url, headers=headers, json={"amount_paise": 500})
    replay = client.post(url, headers=headers, json={"amount_paise": 500})
    assert first.json() == replay.json()
    assert first.json()["balance_paise"] == 500


def test_idempotency_key_cannot_be_reused_with_different_request(client, create_wallet, operator_headers):
    wallet = create_wallet()
    url = f"/accounts/{wallet['account_id']}/deposits"
    headers = {**operator_headers, "Idempotency-Key": "deposit-once"}
    assert client.post(url, headers=headers, json={"amount_paise": 500}).status_code == 200
    assert client.post(url, headers=headers, json={"amount_paise": 501}).status_code == 409
