import django.db.models.deletion
import django_mongodb_backend.fields
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("accounts", "0014_merge_social")]
    operations = [migrations.CreateModel(name="Catch", fields=[
        ("id", django_mongodb_backend.fields.ObjectIdAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("species", models.CharField(max_length=120)),
        ("weight_lb", models.FloatField()),
        ("location", models.CharField(max_length=200)),
        ("caught_at", models.DateField()),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("account", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="catches", to="accounts.account")),
    ], options={"db_table": "catches"})]
