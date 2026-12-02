# Wallet API

Small FastAPI wallet service for simulated balances denominated in integer paise.

## Sign in and use the API

Open [Swagger UI](http://127.0.0.1:8000/docs). The **Authorize** dialog has one field, **SessionToken**. Paste the raw session token there. Swagger sends the token in the header expected by the current environment.

1. Open `POST /sessions/operator` and click **Try it out**. Paste the `OPERATOR_TOKEN` printed at startup into `X-Sign-In-Credential`, then execute the request. Paste the returned `session_token` into **SessionToken**. Under **Operator authentication**, create two wallets and fund the first. Save each wallet's `owner_token` when you create it.
2. Open `POST /sessions/owner/{account_id}`. Enter the funded wallet's ID and paste its `owner_token` into `X-Sign-In-Credential`, then execute the request. Replace **SessionToken** with the returned owner session.
3. Under **Wallet owner authentication**, read the funded wallet's balance and transfer from it. Use the second wallet's ID as the destination. To return to operator actions, restore the operator session in **SessionToken** while it is still active.

Sessions expire 24 hours after sign-in. The sign-in response includes the UTC `expires_at`. Sign in again to get a fresh session. A missing, invalid, or expired session returns `401`. A valid session for a different role or wallet returns `403`. Use integer paise in request bodies, for example `{"amount_paise": 10000}` for INR 100.

## Run locally

From the repository root, run this one command with Python 3.11 or newer.

```sh
python -m wallet
```

On systems that name the executable `python3`, use `python3 -m wallet`.

The launcher creates `.venv`, installs dependencies with pip on the first run, and saves any missing local credentials in the Git-ignored `.env`. It prints the local operator token for Swagger sign-in and binds the server to `127.0.0.1:8000`. Keep `TOKEN_HASH_SALT` consistent when reusing the same database.

After the first run, test with `.\.venv\Scripts\python.exe -m pytest -q` on Windows or `.venv/bin/python -m pytest -q` on macOS/Linux. Tests use isolated temporary databases.

## Structure

- `wallet/__main__.py` runs the local demo from a fresh checkout.
- `app.py` creates the FastAPI application and registers domain routes.
- `wallet/configuration.py` reads and validates environment settings.
- `wallet/database.py` owns SQLite and PostgreSQL connection setup, schema initialization, and transactions.
- `wallet/authentication.py` creates wallet tokens, stores digests, and authorizes operator and owner requests.
- `wallet/token_hashing.py` hashes stored credentials using the environment key.
- `wallet/sessions.py` issues sessions and looks up their expiry and wallet scope.
- `wallet/accounts.py`, `wallet/deposits.py`, and `wallet/transfers.py` each own their API routes and domain operation functions.
- `wallet/money.py` owns the shared balance limit and credit logic.
- `wallet/schemas.py` holds shared request and response models.
- `tests/` covers API behavior using an isolated temporary database.
- `PRD.md` defines the v1 scope and acceptance criteria.

## Catalyst deployment

Deploy `wallet_api` as a Python 3.11 Advanced I/O function using the adapter in `deploy/catalyst/`. Configure these values in the function's environment.

- `DATABASE_URL` is the managed PostgreSQL connection URL. Use the provider's TLS endpoint.
- `SESSION_STORE_URL` is the Valkey connection URL, using `rediss://` for TLS. Valkey stores the token digest and wallet scope with a fixed 24-hour expiry.
- `OPERATOR_TOKEN` is the operator sign-in credential.
- `TOKEN_HASH_SALT` is the persistent key for token hashes.

Both service URLs are optional for local SQLite runs. Keep production values in a Git-ignored `.env.production` or the Catalyst environment settings. The local launcher loads `.env`; it leaves the production profile untouched.

Catalyst reserves the `Authorization` header for its gateway. Hosted routes receive the wallet session in `X-Wallet-Session`. The hosted Swagger **SessionToken** field sets that header. Local Swagger uses bearer authentication.

The function initializes its schema on the first successful invocation. For a new deployment, verify `/server/wallet_api/health` and `/server/wallet_api/docs` before promoting it to Production. The local reviewer command still uses SQLite.

## API outline

- `POST /accounts` creates a wallet. Operator session required. The response returns an owner token once.
- `POST /accounts/{account_id}/deposits` deposits integer paise. Operator session required.
- `GET /accounts/{account_id}/balance` reads a balance. That wallet's owner session required.
- `POST /accounts/{account_id}/transfers` transfers integer paise. Source wallet's owner session required.
- `DELETE /accounts/{account_id}` closes an empty wallet and retains its ledger. Owner session required. A wallet with funds returns `409`.

Send the sign-in credential in the `X-Sign-In-Credential` header on the session endpoints. Send the resulting session token as a bearer token to the protected endpoints. Example request bodies are `{"amount_paise": 500}` for deposits and `{"destination_account_id": "...", "amount_paise": 200}` for transfers.

Clients should send an `Idempotency-Key` header on deposits and transfers and reuse that same key when retrying the same request. Successful responses are saved with the balance update in the database transaction. A replay returns the original response; reusing a key for a different request returns `409`. Keys are scoped per wallet and operation. Requests without a key retain the original at-least-once behavior.

## What I would change

I would add a ledger reconciliation check that detects a balance and ledger total that drift apart.

## Limits

All balances are simulated. This service does not integrate with payment providers or handle real money.
