"""Encryption for what people store with us: broker API keys, secrets and day sessions.

Fernet (AES-128-CBC with an HMAC) under APP_ENCRYPTION_KEY from backend/.env.
The database holds only ciphertext, and nothing decrypted is ever sent to the browser.
"""
from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.config import config


class VaultError(Exception):
    pass


def _fernet() -> Fernet:
    if not config.app_encryption_key:
        raise VaultError("APP_ENCRYPTION_KEY is not set in backend/.env")
    return Fernet(config.app_encryption_key.encode())


def seal(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def unseal(sealed: str | None) -> str | None:
    if not sealed:
        return None
    try:
        return _fernet().decrypt(sealed.encode()).decode()
    except InvalidToken as exc:
        raise VaultError("stored value cannot be decrypted (APP_ENCRYPTION_KEY changed?)") from exc


def tail(plain: str | None, keep: int = 4) -> str | None:
    """What may be shown: the last few characters, like '…w64f'."""
    return f"…{plain[-keep:]}" if plain else None
