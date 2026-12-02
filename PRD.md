# Wallet API v1

## Purpose

A small FastAPI service for simulated wallets denominated in Indian paise. It demonstrates correct, atomic transfers and a compact API that another developer can run locally and deploy on Catalyst.

## Users and access

- An operator provisions wallets and deposits simulated funds.
- Each wallet owner can read that wallet's balance and transfer funds from it.
- Security is always enabled. Local and hosted environments provide secrets through environment variables. Startup fails closed when required secrets are missing.
- Wallet bearer tokens are generated randomly on creation, shown once, and stored only as hashes. The operator token is also supplied as a secret and compared safely.

## API

- `POST /sessions/operator` exchanges the operator credential for an operator session.
- `POST /sessions/owner/{account_id}` exchanges the wallet's owner credential for a session scoped to that wallet.
- `POST /accounts` — operator only. Create an empty wallet. Return its ID and owner token once.
- `POST /accounts/{account_id}/deposits` — operator only. Deposit a positive integer amount of paise.
- `GET /accounts/{account_id}/balance` — wallet owner only. Return the balance in paise.
- `POST /accounts/{account_id}/transfers` — wallet owner only. Transfer a positive integer amount of paise to a destination account. Reject self-transfers and missing accounts.
- `DELETE /accounts/{account_id}` closes a zero-balance wallet owned by the caller. Closed wallets keep their ledger and reject deposits, transfers, and new owner sign-ins.
- `GET /health` — liveness only, with no database details or secrets.

Amounts are JSON integers in paise. Zero, negative, fractional, boolean, malformed, and unreasonably large amounts are rejected. Session tokens use the Authorization header. The two sign-in routes receive the operator or owner credential in the X-Sign-In-Credential header. Responses never include stored token hashes. Errors use stable status codes and generic messages without stack traces or SQL details.

## Money correctness

SQLite is the local database. On Catalyst, use a managed PostgreSQL database. The deployment starts with a new database. A single database transaction debits and credits a transfer together. A conditional debit prevents negative balances. SQLite uses a bounded busy timeout. PostgreSQL locks both transfer accounts in a consistent order and applies credits atomically. No transfer is partially committed.

Deposits and transfers append immutable ledger entries in the same transaction as balance updates. Ledger entries record account, signed paise amount, operation type, and UTC timestamp. The balance is capped at 2^53 − 1 paise to preserve exact integer representation in JavaScript clients. The balance column is the fast current value, while ledger rows make money movement reviewable.

## Security and configuration

- Validate authorization on every protected route and verify account ownership for balance reads and outgoing transfers.
- Operator-only account creation and deposits require an active operator session.
- Sessions use random bearer tokens. Store only their HMAC-SHA-256 digest, scope, and absolute UTC expiry. Expire each session 24 hours after sign-in.
- Generate high-entropy wallet tokens with the standard cryptographic random source and store an HMAC-SHA-256 digest keyed with TOKEN_HASH_SALT. Keep that key in the environment and retain it for the lifetime of the database. Existing owner token digests are upgraded at sign-in and old sessions expire on their original schedule.
- Compare operator credentials with constant-time comparison.
- Parameterized SQL only. No credentials in URLs, logs, or error responses.
- Enforce request body limits at the platform edge, reject unsupported methods and content types, disable CORS unless a specific origin is later required, and use HTTPS in deployment.
- Apply a modest per-IP rate limit at the Catalyst edge for authentication failures and write operations. Configure and verify the rate limit at deployment time. Local development may omit edge enforcement, while route authentication remains mandatory.
- `.env.example` documents required names and safe local defaults. Real `.env` files are ignored by Git. Production values live in Catalyst environment settings.

## Idempotency

Deposits and transfers accept an optional `Idempotency-Key` header (1–128 characters). Successful responses are stored in the same transaction as the balance and ledger updates. Replaying a key with the same request returns the original response; reusing it with a different request returns `409`. Keys are scoped by operation and wallet. Requests without a key retain the original behavior.

## Storage and deployment

- Local mode uses Python's built-in SQLite driver and a file under a configurable data directory.
- Hosted mode uses PostgreSQL for wallet balances and ledger entries. Valkey stores and checks hosted sessions with a 24-hour TTL. Set DATABASE_URL and SESSION_STORE_URL in Catalyst. Startup errors if hosted credentials are missing rather than silently using ephemeral local disk.
- Deploy the FastAPI app through a Catalyst Advanced I/O adapter. Document local and hosted setup in README.
- Do not commit database files, local secrets, or generated credentials.

## Acceptance criteria

- Create account, deposit, read balance, and transfer work through documented HTTP routes.
- Successful transfer debits and credits exact integer-paise amounts.
- Insufficient funds leave both balances and the ledger unchanged.
- Missing, invalid, or expired sessions are rejected. Sign-in credentials cannot authorize protected routes directly. Owners cannot access other wallets. Owners cannot create accounts or deposit.
- Concurrent outgoing transfers never overdraw and total system balance is conserved.
- Input validation rejects invalid amounts, account IDs, and self-transfers.
- Local data survives process restart.
- `pytest` passes, and README gives one-command local run and test instructions.

## Out of scope

Real payment rails, card or bank data, KYC/AML, production financial compliance, FX, fees, refunds, user-password login, session refresh and revocation, administrative dashboard, and a frontend.

## What I would change

For a production wallet, replace this take-home's single operator secret with an identity provider and add audited token revocation, reconciliation, operational alerts, and a formal threat model.
