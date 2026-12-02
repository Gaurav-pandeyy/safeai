from pydantic import BaseModel, ConfigDict, Field


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class DepositRequest(StrictRequest):
    amount_paise: int = Field(gt=0, le=10_000_000_000)


class TransferRequest(DepositRequest):
    destination_account_id: str = Field(min_length=1, max_length=64)


class BalanceResponse(BaseModel):
    account_id: str
    balance_paise: int


class TransferResponse(BaseModel):
    transfer_id: str
    source_account_id: str
    destination_account_id: str
    amount_paise: int
    source_balance_paise: int
