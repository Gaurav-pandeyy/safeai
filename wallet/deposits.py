from typing import Annotated

from fastapi import APIRouter, Header

from wallet.authentication import OPERATOR_TAG, Operator
from wallet.database import transaction
from wallet.idempotency import claim_or_replay, request_fingerprint, save_response
from wallet.money import credit_balance
from wallet.schemas import BalanceResponse, DepositRequest

router = APIRouter(tags=[OPERATOR_TAG])


@router.post("/accounts/{account_id}/deposits", response_model=BalanceResponse)
def deposit_funds(
    account_id: str,
    request: DepositRequest,
    _: Operator,
    idempotency_key: Annotated[str | None, Header(min_length=1, max_length=128)] = None,
) -> BalanceResponse:
    scope = f"deposit:{account_id}"
    fingerprint = request_fingerprint({"amount_paise": request.amount_paise})
    with transaction() as connection:
        if idempotency_key:
            replay = claim_or_replay(connection, scope, idempotency_key, fingerprint)
            if replay is not None:
                return BalanceResponse(**replay)
        balance = credit_balance(connection, account_id, request.amount_paise)
        connection.execute(
            "INSERT INTO ledger (account_id, amount_paise, operation) VALUES (?, ?, 'deposit')",
            (account_id, request.amount_paise),
        )
        response = BalanceResponse(account_id=account_id, balance_paise=balance)
        if idempotency_key:
            save_response(connection, scope, idempotency_key, fingerprint, response.model_dump())
    return response
