"""Django migration 0002: Add Phase 11 Restaurant Print Routing tables."""

import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("printing", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProductionStationModel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("station_id", models.CharField(default=uuid.uuid4, max_length=64, unique=True)),
                ("name", models.CharField(max_length=64, unique=True)),
                ("display_name", models.CharField(max_length=128)),
                ("ticket_type", models.CharField(default="KOT", max_length=32)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="PrinterMappingModel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("station_name", models.CharField(max_length=64, unique=True)),
                ("primary_printer", models.CharField(max_length=128)),
            ],
        ),
        migrations.CreateModel(
            name="RoutingRuleModel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("rule_id", models.CharField(default=uuid.uuid4, max_length=64, unique=True)),
                ("name", models.CharField(max_length=128)),
                ("rule_type", models.CharField(default="CATEGORY", max_length=32)),
                ("target_value", models.CharField(max_length=128)),
                ("station_name", models.CharField(default="KITCHEN", max_length=64)),
                ("priority", models.IntegerField(default=10)),
                ("enabled", models.BooleanField(default=True)),
            ],
            options={"ordering": ["-priority"]},
        ),
        migrations.CreateModel(
            name="PrinterBackupModel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("station_name", models.CharField(max_length=64, unique=True)),
                ("primary_printer", models.CharField(max_length=128)),
                ("secondary_printer", models.CharField(blank=True, default="", max_length=128)),
                ("emergency_printer", models.CharField(blank=True, default="", max_length=128)),
            ],
        ),
    ]
