import hmac
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from wallet import configuration
from wallet.database import transaction
from wallet.sessions import SessionResponse, find_active_session, issue_session
from wallet.token_hashing import legacy_token_digest, token_digest

OPERATOR_TAG = "Operator authentication"
OWNER_TAG = "Wallet owner authentication"

router = APIRouter(tags=["Sign in"])

SignInCredential = Annotated[
    str | None,
    Header(
        alias="X-Sign-In-Credential",
        description="Enter the raw operator token or this wallet's owner token.",
    ),
]
SessionCredential = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(HTTPBearer(
        scheme_name="SessionToken",
        description="Use the session_token returned by a sign-in endpoint. It expires after 24 hours.",
        auto_error=False,
    )),
]


def create_owner_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, token_digest(token)


def invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def session_account_id(authorization: SessionCredential) -> str | None:
    if authorization is None:
        raise invalid_credentials()
    session = find_active_session(authorization.credentials)
    if session is None:
        raise invalid_credentials()
    return session[0]


SessionAccount = Annotated[str | None, Depends(session_account_id)]


def require_operator(session_account: SessionAccount) -> None:
    if session_account is not None:
        raise HTTPException(status_code=403, detail="Access denied")


def require_account_owner(account_id: str, session_account: SessionAccount) -> None:
    if session_account != account_id:
        raise HTTPException(status_code=403, detail="Access denied")


Operator = Annotated[None, Depends(require_operator)]


@router.post("/sessions/operator", status_code=201)
def sign_in_operator(response: Response, credential: SignInCredential = None) -> SessionResponse:
    expected = configuration.settings.operator_token.encode()
    if credential is None or not hmac.compare_digest(credential.encode(), expected):
        raise invalid_credentials()
    response.headers["Cache-Control"] = "no-store"
    return issue_session()


@router.post("/sessions/owner/{account_id}", status_code=201)
def sign_in_owner(account_id: str, response: Response, credential: SignInCredential = None) -> SessionResponse:
    if credential is None:
        raise invalid_credentials()
    digest = token_digest(credential)
    with transaction() as connection:
        # Upgrade a verified legacy credential without changing the owner's token.
        connection.execute(
            "UPDATE accounts SET token_hash = ? WHERE id = ? AND token_hash = ? AND closed_at IS NULL",
            (digest, account_id, legacy_token_digest(credential)),
        )
        account = connection.execute(
            "SELECT 1 FROM accounts WHERE id = ? AND token_hash = ? AND closed_at IS NULL",
            (account_id, digest),
        ).fetchone()
        if account is None:
            raise invalid_credentials()
    response.headers["Cache-Control"] = "no-store"
    return issue_session(account_id)
