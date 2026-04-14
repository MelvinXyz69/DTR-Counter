from decimal import Decimal

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="DTRRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("work_date", models.DateField(unique=True)),
                ("time_in", models.TimeField()),
                ("time_out", models.TimeField()),
                (
                    "accredited_hours",
                    models.DecimalField(decimal_places=2, default=Decimal("2.0"), max_digits=4),
                ),
                ("notes", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-work_date"]},
        ),
    ]
