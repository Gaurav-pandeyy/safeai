import os
import re
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    operator_token: str = os.getenv("OPERATOR_TOKEN", "")
    token_hash_salt: str = os.getenv("TOKEN_HASH_SALT", "")
    database_path: str = os.getenv("DATABASE_PATH", "./data/wallet.db")
    database_url: str = os.getenv("DATABASE_URL", "")
    session_store_url: str = os.getenv("SESSION_STORE_URL", "")
    deployment_env: str = os.getenv("DEPLOYMENT_ENV", "local")

    @property
    def hosted_database(self) -> bool:
        return bool(self.database_url)

    def validate(self) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", self.operator_token):
            raise RuntimeError("OPERATOR_TOKEN must be a URL-safe token of at least 32 characters")
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", self.token_hash_salt):
            raise RuntimeError("TOKEN_HASH_SALT must be a URL-safe secret of at least 32 characters")
        if (os.getenv("VERCEL") == "1" or self.deployment_env == "production") and not self.hosted_database:
            raise RuntimeError("Hosted deployments require DATABASE_URL")
        if self.hosted_database and not self.database_url.startswith(("postgresql://", "postgres://")):
            raise RuntimeError("DATABASE_URL must use postgresql:// or postgres://")
        if self.session_store_url and not self.session_store_url.startswith("rediss://"):
            raise RuntimeError("SESSION_STORE_URL must use rediss:// for TLS")


settings = Settings()
