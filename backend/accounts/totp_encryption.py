
import os

from cryptography.fernet import Fernet, InvalidToken
from django.core.exceptions import ImproperlyConfigured


def get_totp_cipher():
    """Load the encryption key from the environment."""
    key = os.environ.get("TOTP_ENCRYPTION_KEY")

    if not key:
        raise ImproperlyConfigured(
            "TOTP_ENCRYPTION_KEY is not configured."
        )

    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured(
            "TOTP_ENCRYPTION_KEY is invalid."
        ) from exc


def encrypt_totp_secret(secret):
    """Encrypt a TOTP secret before storing it in MongoDB."""
    if not isinstance(secret, str) or not secret:
        raise ValueError("TOTP secret must be a non-empty string.")

    return get_totp_cipher().encrypt(
        secret.encode("utf-8")
    ).decode("utf-8")


def decrypt_totp_secret(encrypted_secret):
    """Decrypt a stored TOTP secret when verification is needed."""
    try:
        return get_totp_cipher().decrypt(
            encrypted_secret.encode("utf-8")
        ).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError(
            "Unable to decrypt the TOTP secret."
        ) from exc
