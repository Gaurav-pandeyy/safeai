from fastapi import HTTPException

# JavaScript clients can represent every integer up to this limit exactly.
MAX_BALANCE_PAISE = 2**53 - 1


def credit_balance(connection, account_id: str, amount_paise: int) -> int:
    updated = connection.execute(
        "UPDATE accounts SET balance_paise = balance_paise + ? "
        "WHERE id = ? AND closed_at IS NULL AND balance_paise <= ? RETURNING balance_paise",
        (amount_paise, account_id, MAX_BALANCE_PAISE - amount_paise),
    ).fetchall()
    if updated:
        return updated[0][0]
    if connection.execute("SELECT 1 FROM accounts WHERE id = ? AND closed_at IS NULL", (account_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="Account not found")
    raise HTTPException(status_code=409, detail="Balance limit exceeded")
