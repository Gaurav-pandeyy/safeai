import hashlib
import hmac

from wallet import configuration


def token_digest(token: str) -> str:
    key = configuration.settings.token_hash_salt.encode()
    digest = hmac.digest(key, token.encode(), "sha256")
    return "hmac-sha256:" + digest.hex()


def legacy_token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
