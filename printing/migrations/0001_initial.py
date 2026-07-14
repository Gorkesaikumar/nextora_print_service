# Generated migration for printing app

import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="PrintJob",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("job_id", models.CharField(default=uuid.uuid4, max_length=64, unique=True)),
                ("invoice_id", models.CharField(blank=True, default="", max_length=64)),
                ("printer_profile", models.CharField(default="POS_Default", max_length=128)),
                ("receipt_type", models.CharField(default="INVOICE", max_length=32)),
                ("payload_json", models.TextField(default="{}")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("PENDING", "Pending"),
                            ("QUEUED", "Queued"),
                            ("PRINTING", "Printing"),
                            ("PRINTED", "Printed"),
                            ("FAILED", "Failed"),
                            ("CANCELLED", "Cancelled"),
                        ],
                        default="PENDING",
                        max_length=32,
                    ),
                ),
                ("error_message", models.TextField(blank=True, default="")),
                ("retry_count", models.IntegerField(default=0)),
                ("duration_ms", models.IntegerField(default=0)),
                ("copies", models.IntegerField(default=1)),
                ("cashier", models.CharField(blank=True, default="", max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="PrinterAdminSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("enable_printing", models.BooleanField(default=True)),
                ("receipt_width", models.IntegerField(default=80)),
                ("default_printer_profile", models.CharField(default="POS_Default", max_length=128)),
                ("auto_print", models.BooleanField(default=True)),
                ("reprint_allowed", models.BooleanField(default=True)),
                ("max_copies", models.IntegerField(default=3)),
                ("timeout_seconds", models.IntegerField(default=5)),
            ],
        ),
    ]
