import secrets

from fastapi import APIRouter, Depends, HTTPException

from wallet.authentication import OWNER_TAG, require_account_owner
from wallet.database import lock_transfer_accounts, transaction
from wallet.money import credit_balance
from wallet.schemas import TransferRequest, TransferResponse

router = APIRouter(tags=[OWNER_TAG])


@router.post("/accounts/{account_id}/transfers", response_model=TransferResponse)
def transfer_funds(
    account_id: str,
    request: TransferRequest,
    _: None = Depends(require_account_owner),
) -> TransferResponse:
    if account_id == request.destination_account_id:
        raise HTTPException(status_code=422, detail="Source and destination must differ")
    transfer_id = secrets.token_urlsafe(12)
    with transaction() as connection:
        lock_transfer_accounts(connection, account_id, request.destination_account_id)
        debit = connection.execute(
            "UPDATE accounts SET balance_paise = balance_paise - ? "
            "WHERE id = ? AND balance_paise >= ?",
            (request.amount_paise, account_id, request.amount_paise),
        )
        if debit.rowcount == 0:
            exists = connection.execute(
                "SELECT 1 FROM accounts WHERE id = ?", (account_id,)
            ).fetchone()
            if exists is None:
                raise HTTPException(status_code=404, detail="Account not found")
            raise HTTPException(status_code=409, detail="Insufficient funds")
        credit_balance(connection, request.destination_account_id, request.amount_paise)
        connection.executemany(
            "INSERT INTO ledger (account_id, amount_paise, operation) VALUES (?, ?, ?)",
            [
                (account_id, -request.amount_paise, "transfer_out"),
                (request.destination_account_id, request.amount_paise, "transfer_in"),
            ],
        )
        balance = connection.execute(
            "SELECT balance_paise FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()[0]
    return TransferResponse(
        transfer_id=transfer_id,
        source_account_id=account_id,
        destination_account_id=request.destination_account_id,
        amount_paise=request.amount_paise,
        source_balance_paise=balance,
    )
