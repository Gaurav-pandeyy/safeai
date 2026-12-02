import os
import sqlite3
from contextlib import contextmanager, suppress

from wallet import configuration

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    balance_paise BIGINT NOT NULL DEFAULT 0 CHECK (balance_paise >= 0),
    closed_at TEXT
);
CREATE TABLE IF NOT EXISTS ledger (
    id __LEDGER_ID__,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    amount_paise BIGINT NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('deposit', 'transfer_in', 'transfer_out')),
    created_at __TIMESTAMP__ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ledger_account_id ON ledger(account_id);
CREATE TABLE IF NOT EXISTS idempotency_requests (
    scope TEXT NOT NULL,
    key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_status INTEGER NOT NULL,
    response_body TEXT NOT NULL,
    PRIMARY KEY (scope, key)
);
"""
SESSION_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    account_id TEXT REFERENCES accounts(id),
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_expires_at ON sessions(expires_at);
"""


class DatabaseUnavailable(RuntimeError):
    pass


class PostgresConnection:
    """Use the wallet's positional SQL bindings with Psycopg."""

    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, parameters=()):
        return self.connection.execute(query.replace("?", "%s"), parameters)

    def executemany(self, query, parameters):
        with self.connection.cursor() as cursor:
            cursor.executemany(query.replace("?", "%s"), parameters)


@contextmanager
def database_connection():
    settings = configuration.settings
    if settings.hosted_database:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict

        try:
            options = conninfo_to_dict(settings.database_url)
            options.setdefault("sslmode", "require")
            options.setdefault("connect_timeout", "5")
            if settings.deployment_env != "test" and options["sslmode"] not in {
                "require", "verify-ca", "verify-full"
            }:
                raise DatabaseUnavailable("Hosted PostgreSQL requires TLS")
            with psycopg.connect(**options, autocommit=True, prepare_threshold=None) as connection:
                yield PostgresConnection(connection)
        except psycopg.Error as error:
            raise DatabaseUnavailable() from error
        return

    connection = None
    try:
        os.makedirs(os.path.dirname(os.path.abspath(settings.database_path)), exist_ok=True)
        connection = sqlite3.connect(settings.database_path, timeout=5, isolation_level=None)
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
    except (sqlite3.Error, OSError) as error:
        raise DatabaseUnavailable() from error
    finally:
        if connection is not None:
            connection.close()


@contextmanager
def transaction():
    with database_connection() as connection:
        if isinstance(connection, PostgresConnection):
            with connection.connection.transaction():
                yield connection
            return
        connection.execute("BEGIN IMMEDIATE")
        try:
            yield connection
            connection.execute("COMMIT")
        except BaseException:
            with suppress(sqlite3.Error):
                connection.execute("ROLLBACK")
            raise


def lock_transfer_accounts(connection, source_id: str, destination_id: str) -> None:
    if isinstance(connection, PostgresConnection):
        # Opposite-direction transfers acquire the same locks in the same order.
        connection.execute(
            "SELECT id FROM accounts WHERE id IN (?, ?) ORDER BY id FOR UPDATE",
            (source_id, destination_id),
        ).fetchall()


def initialize_database() -> None:
    with transaction() as connection:
        if isinstance(connection, PostgresConnection):
            # Serialize schema setup across concurrent serverless cold starts.
            connection.execute("SELECT pg_advisory_xact_lock(742163520911)").fetchone()
            schema = SCHEMA.replace("__LEDGER_ID__", "BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY")
            schema = schema.replace("__TIMESTAMP__", "TIMESTAMPTZ")
        else:
            schema = SCHEMA.replace("__LEDGER_ID__", "INTEGER PRIMARY KEY")
            schema = schema.replace("__TIMESTAMP__", "TEXT")
        if not configuration.settings.session_store_url:
            schema += SESSION_SCHEMA
        for statement in schema.strip().rstrip(";").split(";"):
            connection.execute(statement)
        if isinstance(connection, PostgresConnection):
            connection.execute("ALTER TABLE accounts ADD COLUMN IF NOT EXISTS closed_at TEXT")
        else:
            columns = connection.execute("PRAGMA table_info(accounts)").fetchall()
            if not any(column[1] == "closed_at" for column in columns):
                connection.execute("ALTER TABLE accounts ADD COLUMN closed_at TEXT")
