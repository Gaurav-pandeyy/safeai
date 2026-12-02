from fastapi import APIRouter

from wallet.authentication import OPERATOR_TAG, Operator
from wallet.database import transaction
from wallet.money import credit_balance
from wallet.schemas import BalanceResponse, DepositRequest

router = APIRouter(tags=[OPERATOR_TAG])


@router.post("/accounts/{account_id}/deposits", response_model=BalanceResponse)
def deposit_funds(account_id: str, request: DepositRequest, _: Operator) -> BalanceResponse:
    with transaction() as connection:
        balance = credit_balance(connection, account_id, request.amount_paise)
        connection.execute(
            "INSERT INTO ledger (account_id, amount_paise, operation) VALUES (?, ?, 'deposit')",
            (account_id, request.amount_paise),
        )
    return BalanceResponse(account_id=account_id, balance_paise=balance)
