from django.db import models
from django.utils import timezone

class Account(models.Model):
    """A registered user, saved in the "accounts" collection."""

    first_name = models.CharField(max_length=20)
    last_name = models.CharField(max_length=20)
    email = models.EmailField(unique=True)  # saved in lowercase
    username = models.CharField(max_length=16, unique=True)  # saved in lowercase
    password = models.CharField(max_length=128)  # a salted hash, never the real password

    class Meta:
        db_table = "accounts"

    def __str__(self):
        return self.username
    
class AuthenticationSettings(models.Model):
    TRUST_CHOICES = [
        ("Lenient", "Lenient"),
        ("Moderate", "Moderate"),
        ("Strict", "Strict"),
    ]

    account = models.OneToOneField(
        Account,
        on_delete=models.CASCADE,
        related_name="authentication_settings"
    )

    trust_level = models.CharField(
        max_length=10,
        choices=TRUST_CHOICES,
        default="Lenient"
    )

    email_verified = models.BooleanField(
    default=False
    
    )

    authenticator_verified = models.BooleanField(
    default=False
    
    )

    class Meta:
        db_table = "authentication_settings"

    def __str__(self):
        return f"{self.account.username} - {self.trust_level}"


class EmailVerificationChallenge(models.Model):
    """Stores a temporary email verification challenge."""

    account = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name="email_verification_challenges",
    )

    code_hash = models.CharField(max_length=128)

    created_at = models.DateTimeField(default=timezone.now)

    expires_at = models.DateTimeField()

    attempts = models.PositiveIntegerField(default=0)

    used = models.BooleanField(default=False)

    class Meta:
        db_table = "email_verification_challenges"

    def __str__(self):
        return f"Email verification challenge for {self.account.username}"

class AuthenticatorEnrollment(models.Model):
    """Stores an authenticator enrollment for an account."""

    account = models.OneToOneField(
        Account,
        on_delete=models.CASCADE,
        related_name="authenticator_enrollment",
    )

    secret_encrypted = models.TextField()

    created_at = models.DateTimeField(default=timezone.now)

    verified = models.BooleanField(default=False)

    last_used_step = models.BigIntegerField(
        null=True,
        blank=True,
    )

    failed_attempts = models.PositiveIntegerField(default=0)

    locked_until = models.DateTimeField(
    null=True,
    blank=True,
    
    )

    class Meta:
        db_table = "authenticator_enrollments"

    def __str__(self):
        return f"Authenticator enrollment for {self.account.username}"

# Register WebAuthn models with Django's app registry.
from .passkey_models import PasskeyCredential, PasskeyChallenge


class AccountSession(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="sessions")
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "account_sessions"
