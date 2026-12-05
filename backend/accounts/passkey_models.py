from django.db import models
from django.utils import timezone
from .models import Account

class PasskeyCredential(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='passkeys')
    credential_id = models.TextField(unique=True)
    public_key = models.TextField()
    sign_count = models.BigIntegerField(default=0)
    label = models.CharField(max_length=80, default='Passkey')
    created_at = models.DateTimeField(default=timezone.now)
    class Meta:
        db_table = 'passkey_credentials'

class PasskeyChallenge(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='passkey_challenges')
    challenge_hash = models.CharField(max_length=64, unique=True)
    purpose = models.CharField(max_length=16)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    class Meta:
        db_table = 'passkey_challenges'
