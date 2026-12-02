import secrets

from fastapi import APIRouter, Depends, HTTPException, Response

from wallet.authentication import OPERATOR_TAG, OWNER_TAG, Operator, create_owner_token, require_account_owner
from wallet.database import database_connection, transaction
from wallet.schemas import BalanceResponse

router = APIRouter()


@router.post("/accounts", status_code=201, tags=[OPERATOR_TAG])
def create_account(response: Response, _: Operator) -> dict[str, str]:
    account_id = secrets.token_urlsafe(12)
    owner_token, token_hash = create_owner_token()
    with transaction() as connection:
        connection.execute(
            "INSERT INTO accounts (id, token_hash) VALUES (?, ?)",
            (account_id, token_hash),
        )
    response.headers["Cache-Control"] = "no-store"
    return {"account_id": account_id, "owner_token": owner_token}


@router.get("/accounts/{account_id}/balance", response_model=BalanceResponse, tags=[OWNER_TAG])
def read_balance(
    account_id: str, response: Response, _: None = Depends(require_account_owner)
) -> BalanceResponse:
    with database_connection() as connection:
        row = connection.execute(
            "SELECT balance_paise FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")
    response.headers["Cache-Control"] = "no-store"
    return BalanceResponse(account_id=account_id, balance_paise=row[0])
