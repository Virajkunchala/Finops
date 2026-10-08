"""Password and opaque-token security primitives."""

import hashlib
import secrets

from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a password with the recommended Argon2id configuration."""

    return password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against its stored Argon2id hash."""

    return password_hasher.verify(password, stored_hash)


def new_secret() -> str:
    """Generate a high-entropy URL-safe session or CSRF token."""

    return secrets.token_urlsafe(32)


def hash_secret(secret: str) -> str:
    """Hash high-entropy tokens before persisting or comparing them."""

    return hashlib.sha256(secret.encode("utf-8")).hexdigest()
