import secrets

from django.contrib.auth.hashers import make_password, check_password


def generate_verification_code():
    """Generate a cryptographically secure six-digit code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_verification_code(code):
    """Store a hash rather than the original verification code."""
    return make_password(code)


def verify_code_hash(code, stored_hash):
    """Compare a submitted code against its stored hash."""
    return check_password(code, stored_hash)