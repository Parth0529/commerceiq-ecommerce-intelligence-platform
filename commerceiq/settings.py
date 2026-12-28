"""Keep each Neon connection bundle together. Never expose secrets to the UI."""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

from . import ROOT

S3_KEYS = ("AWS_ENDPOINT_URL_S3", "AWS_REGION", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")


@dataclass(frozen=True, repr=False)
class Storage:
    endpoint: str
    region: str
    key: str
    secret: str

    def check(self):
        target = urlsplit(self.endpoint)
        loopback = target.hostname in ("localhost", "127.0.0.1", "::1")
        if (
            not target.hostname
            or target.username
            or target.password
            or target.query
            or target.fragment
            or (target.scheme != "https" and not (target.scheme == "http" and loopback))
        ):
            raise ValueError("Invalid storage endpoint. Use HTTPS or a local test endpoint.")


@dataclass(frozen=True, repr=False)
class Settings:
    database: str = ""
    direct: str = ""
    storage: Storage | None = None
    branch: str = ""
    legacy: bool = False

    @property
    def cache_key(self):
        # Isolate Streamlit caches across credential, source and branch changes.
        pieces = [self.database, self.branch]
        if self.storage:
            pieces.extend(
                [self.storage.endpoint, self.storage.region, self.storage.key, self.storage.secret]
            )
        return hashlib.sha256("\0".join(pieces).encode()).hexdigest()


def read_settings(root: Path = ROOT, environ=None) -> Settings:
    env = os.environ if environ is None else environ
    if env.get("COMMERCEIQ_OFFLINE") == "1":
        return Settings()
    # Keep the original local PostgreSQL launcher's explicit override isolated.
    if env.get("COMMERCEIQ_DATABASE_URL"):
        return Settings(database=env["COMMERCEIQ_DATABASE_URL"], legacy=True)
    if env.get("DATABASE_URL") or env.get("DATABASE_URL_UNPOOLED") or env.get("AWS_ENDPOINT_URL_S3"):
        values = env
    else:
        # Match Neon's default choice. Never combine keys from different files.
        path = root / ".env" if (root / ".env").is_file() else root / ".env.local"
        if not path.is_file():
            return Settings()
        values = dotenv_values(path, interpolate=False, encoding="utf-8-sig")
    pooled = values.get("DATABASE_URL") or ""
    direct = values.get("DATABASE_URL_UNPOOLED") or ""
    branch = values.get("NEON_BRANCH") or ""
    storage = None
    if values.get("AWS_ENDPOINT_URL_S3") or branch:
        if not all(values.get(k) for k in S3_KEYS):
            raise ValueError("Incomplete Neon Object Storage configuration. Run neon deploy.")
        storage = Storage(*(values[key] for key in S3_KEYS))
        storage.check()
        if not pooled:
            raise ValueError("Storage configured without DATABASE_URL.")
    if direct and not pooled:
        raise ValueError("DATABASE_URL is missing.")
    return Settings(pooled, direct, storage, branch)
