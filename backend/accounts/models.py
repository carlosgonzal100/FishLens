from django.db import models
from django.utils import timezone

class Account(models.Model):
    """A registered user, saved in the "accounts" collection."""

    first_name = models.CharField(max_length=20)
    last_name = models.CharField(max_length=20)
    email = models.EmailField(unique=True)  # saved in lowercase
    username = models.CharField(max_length=16, unique=True)  # saved in lowercase
    password = models.CharField(max_length=128)  # a salted hash, never the real password
    # User Story 2.2: a small JPEG saved as a data URL ("data:image/jpeg;base64,...").
    # Empty when the user hasn't set a picture.
    profile_picture = models.TextField(blank=True, default="")
    is_private = models.BooleanField(default=False)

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

class StepUpVerification(models.Model):
    """Pending verification bound to one account session and requested change."""
    session = models.ForeignKey(AccountSession, on_delete=models.CASCADE, related_name="step_up_verifications")
    action = models.CharField(max_length=40)
    request_digest = models.CharField(max_length=64)
    trust_level = models.CharField(max_length=10, choices=AuthenticationSettings.TRUST_CHOICES)
    required_factors = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "step_up_verifications"


class StepUpFactorProof(models.Model):
    """One successful proof per distinct method per verification."""
    FACTOR_CHOICES = [("email", "Email"), ("authenticator", "Authenticator"), ("passkey", "Passkey")]
    verification = models.ForeignKey(StepUpVerification, on_delete=models.CASCADE, related_name="factor_proofs")
    factor = models.CharField(max_length=16, choices=FACTOR_CHOICES)
    verified_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "step_up_factor_proofs"
        constraints = [models.UniqueConstraint(fields=["verification", "factor"], name="unique_step_up_factor")]


class StepUpAuthorization(models.Model):
    """At most one authorization per verification; only its hash is stored."""
    verification = models.OneToOneField(StepUpVerification, on_delete=models.CASCADE, related_name="authorization")
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "step_up_authorizations"


class StepUpChallenge(models.Model):
    verification = models.ForeignKey(StepUpVerification, on_delete=models.CASCADE)
    factor = models.CharField(max_length=16)
    secret_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
    used = models.BooleanField(default=False)

    class Meta:
        db_table = 'step_up_challenges'
        constraints = [models.UniqueConstraint(fields=['verification', 'factor'], name='unique_step_up_challenge')]

from .auth_change_lock import AuthenticationChangeLock


class PendingEmailChange(models.Model):
    account = models.OneToOneField(Account, on_delete=models.CASCADE)
    session = models.ForeignKey(AccountSession, on_delete=models.CASCADE)
    verification = models.ForeignKey(StepUpVerification, on_delete=models.CASCADE)
    old_email = models.EmailField()
    new_email = models.EmailField()
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'pending_email_changes'


class Follow(models.Model):
    """One user following another, saved in the "follows" collection (User Stories 3.1 and 3.2).

    Following a public account is accepted right away. Following a private account
    starts as a request, which that account's owner approves or declines.
    """

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        ACCEPTED = "accepted", "Accepted"

    follower = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="following_links")
    following = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="follower_links")
    # Follows saved before User Story 3.2 were all accepted.
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACCEPTED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "follows"
        # Someone can follow (or ask to follow) the same account only once.
        constraints = [
            models.UniqueConstraint(fields=["follower", "following"], name="unique_follow"),
        ]

    def __str__(self):
        return f"{self.follower} -> {self.following} ({self.status})"


class Catch(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="catches")
    species = models.CharField(max_length=120)
    weight_lb = models.FloatField()
    location = models.CharField(max_length=200)
    caught_at = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "catches"
