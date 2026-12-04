# Adds private accounts and follow requests (User Story 3.2). Existing accounts
# start out public, and existing follows are already accepted.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_follow"),
    ]

    operations = [
        migrations.AddField(
            model_name="account",
            name="is_private",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="follow",
            name="status",
            field=models.CharField(
                choices=[("requested", "Requested"), ("accepted", "Accepted")],
                default="accepted",
                max_length=10,
            ),
        ),
    ]
