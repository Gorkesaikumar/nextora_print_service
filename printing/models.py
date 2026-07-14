"""Django ORM models for Nextora POS Print Engine integration."""

import uuid
from django.db import models


class PrintJobStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    QUEUED = "QUEUED", "Queued"
    PRINTING = "PRINTING", "Printing"
    PRINTED = "PRINTED", "Printed"
    FAILED = "FAILED", "Failed"
    CANCELLED = "CANCELLED", "Cancelled"


class PrintJob(models.Model):
    """Represents a receipt print job sent or queued from Nextora POS to the Print Engine."""

    job_id = models.CharField(max_length=64, unique=True, default=uuid.uuid4)
    invoice_id = models.CharField(max_length=64, blank=True, default="")
    printer_profile = models.CharField(max_length=128, default="POS_Default")
    receipt_type = models.CharField(max_length=32, default="INVOICE")
    payload_json = models.TextField(default="{}")
    status = models.CharField(
        max_length=32,
        choices=PrintJobStatus.choices,
        default=PrintJobStatus.PENDING,
    )
    error_message = models.TextField(blank=True, default="")
    retry_count = models.IntegerField(default=0)
    duration_ms = models.IntegerField(default=0)
    copies = models.IntegerField(default=1)
    cashier = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "printing"
        ordering = ["-created_at"]

    def __str__(self):
        return f"PrintJob({self.job_id}, {self.invoice_id}, {self.status})"


class PrinterAdminSetting(models.Model):
    """Admin configuration settings for Nextora POS Printing integration."""

    enable_printing = models.BooleanField(default=True)
    receipt_width = models.IntegerField(default=80)
    default_printer_profile = models.CharField(max_length=128, default="POS_Default")
    auto_print = models.BooleanField(default=True)
    reprint_allowed = models.BooleanField(default=True)
    max_copies = models.IntegerField(default=3)
    timeout_seconds = models.IntegerField(default=5)

    class Meta:
        app_label = "printing"

    @classmethod
    def get_settings(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj


class ProductionStationModel(models.Model):
    """Restaurant production station configuration (Kitchen, Bar, Bakery, Dessert)."""

    station_id = models.CharField(max_length=64, unique=True, default=uuid.uuid4)
    name = models.CharField(max_length=64, unique=True)
    display_name = models.CharField(max_length=128)
    ticket_type = models.CharField(max_length=32, default="KOT")
    is_active = models.BooleanField(default=True)

    class Meta:
        app_label = "printing"
        ordering = ["name"]


class PrinterMappingModel(models.Model):
    """Mapping between a production station and its primary printer."""

    station_name = models.CharField(max_length=64, unique=True)
    primary_printer = models.CharField(max_length=128)

    class Meta:
        app_label = "printing"


class RoutingRuleModel(models.Model):
    """Configurable rule routing menu items/categories to a production station."""

    rule_id = models.CharField(max_length=64, unique=True, default=uuid.uuid4)
    name = models.CharField(max_length=128)
    rule_type = models.CharField(max_length=32, default="CATEGORY")
    target_value = models.CharField(max_length=128)
    station_name = models.CharField(max_length=64, default="KITCHEN")
    priority = models.IntegerField(default=10)
    enabled = models.BooleanField(default=True)

    class Meta:
        app_label = "printing"
        ordering = ["-priority"]


class PrinterBackupModel(models.Model):
    """Backup failover printer hierarchy for a production station."""

    station_name = models.CharField(max_length=64, unique=True)
    primary_printer = models.CharField(max_length=128)
    secondary_printer = models.CharField(max_length=128, blank=True, default="")
    emergency_printer = models.CharField(max_length=128, blank=True, default="")

    class Meta:
        app_label = "printing"

