from concurrent.futures import ThreadPoolExecutor


def test_transfer_succeeds_and_preserves_total(client, create_wallet, operator_headers):
    source, destination = create_wallet(), create_wallet()
    client.post(
        f"/accounts/{source['account_id']}/deposits",
        headers=operator_headers,
        json={"amount_paise": 1000},
    )
    owner = {"Authorization": f"Bearer {source['session_token']}"}
    response = client.post(
        f"/accounts/{source['account_id']}/transfers",
        headers=owner,
        json={"destination_account_id": destination["account_id"], "amount_paise": 400},
    )
    assert response.status_code == 200
    source_balance = client.get(f"/accounts/{source['account_id']}/balance", headers=owner).json()["balance_paise"]
    dest_owner = {"Authorization": f"Bearer {destination['session_token']}"}
    dest_balance = client.get(f"/accounts/{destination['account_id']}/balance", headers=dest_owner).json()["balance_paise"]
    assert (source_balance, dest_balance) == (600, 400)


def test_insufficient_funds_transfer_is_refused_without_changes(client, create_wallet):
    source, destination = create_wallet(), create_wallet()
    owner = {"Authorization": f"Bearer {source['session_token']}"}
    response = client.post(
        f"/accounts/{source['account_id']}/transfers",
        headers=owner,
        json={"destination_account_id": destination["account_id"], "amount_paise": 1},
    )
    assert response.status_code == 409
    assert client.get(f"/accounts/{source['account_id']}/balance", headers=owner).json()["balance_paise"] == 0


def test_concurrent_transfers_do_not_overdraw_or_create_money(client, create_wallet, operator_headers):
    source, destinations = create_wallet(), [create_wallet() for _ in range(4)]
    client.post(
        f"/accounts/{source['account_id']}/deposits",
        headers=operator_headers,
        json={"amount_paise": 100},
    )
    owner = {"Authorization": f"Bearer {source['session_token']}"}

    def transfer(destination):
        return client.post(
            f"/accounts/{source['account_id']}/transfers",
            headers=owner,
            json={"destination_account_id": destination["account_id"], "amount_paise": 60},
        ).status_code

    with ThreadPoolExecutor(max_workers=4) as executor:
        statuses = list(executor.map(transfer, destinations))
    assert sorted(statuses) == [200, 409, 409, 409]
    source_left = client.get(f"/accounts/{source['account_id']}/balance", headers=owner).json()["balance_paise"]
    credited = sum(
        client.get(
            f"/accounts/{wallet['account_id']}/balance",
            headers={"Authorization": f"Bearer {wallet['session_token']}"},
        ).json()["balance_paise"]
        for wallet in destinations
    )
    assert source_left + credited == 100



def test_missing_destination_rolls_back_debit(client, create_wallet, operator_headers):
    source = create_wallet()
    account_url = f"/accounts/{source['account_id']}"
    owner = {"Authorization": f"Bearer {source['session_token']}"}
    deposit = client.post(
        f"{account_url}/deposits", headers=operator_headers, json={"amount_paise": 100}
    )
    assert deposit.status_code == 200

    transfer = client.post(
        f"{account_url}/transfers",
        headers=owner,
        json={"destination_account_id": "missing", "amount_paise": 60},
    )

    assert transfer.status_code == 404
    assert client.get(f"{account_url}/balance", headers=owner).json()["balance_paise"] == 100
