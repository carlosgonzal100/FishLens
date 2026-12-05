from django.db import models
from .models import Account

class AuthenticationChangeLock(models.Model):
    account = models.OneToOneField(Account, on_delete=models.CASCADE)
    class Meta:
        db_table = 'authentication_change_locks'
