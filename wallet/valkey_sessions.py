from datetime import datetime
from functools import lru_cache

from wallet import configuration
from wallet.database import DatabaseUnavailable


@lru_cache(maxsize=2)
def client(url: str):
    from redis import Redis

    return Redis.from_url(
        url, decode_responses=True, socket_connect_timeout=5, socket_timeout=5,
        ssl_cert_reqs="required", ssl_check_hostname=True,
    )


def store_session(digest: str, account_id: str | None, expires_at: datetime) -> None:
    from redis.exceptions import RedisError

    try:
        client(configuration.settings.session_store_url).set(
            "wallet-api:session:" + digest, account_id or "",
            pxat=int(expires_at.timestamp() * 1000),
        )
    except RedisError as error:
        raise DatabaseUnavailable("Session store unavailable") from error


def load_session(digest: str) -> tuple[str | None] | None:
    from redis.exceptions import RedisError

    try:
        account_id = client(configuration.settings.session_store_url).get("wallet-api:session:" + digest)
    except RedisError as error:
        raise DatabaseUnavailable("Session store unavailable") from error
    return None if account_id is None else (account_id or None,)
