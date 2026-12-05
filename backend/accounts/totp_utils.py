
import pyotp


def generate_totp_secret():
    """Generate a unique secret for Google Authenticator."""
    return pyotp.random_base32()


def generate_totp_setup_uri(secret, username):
    """Generate an authenticator-compatible setup URI."""
    totp = pyotp.TOTP(secret)

    return totp.provisioning_uri(
        name=username,
        issuer_name="FishLens",
    )


def verify_totp_code(secret, code):
    """Check a six-digit authenticator code."""
    if not isinstance(code, str):
        return False

    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return False

    totp = pyotp.TOTP(secret)

    return totp.verify(code, valid_window=0)
