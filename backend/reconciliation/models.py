from django.conf import settings
from django.db import models


class TradeSource(models.TextChoices):
    INTERNAL = "INTERNAL", "Internal"
    CUSTODIAN = "CUSTODIAN", "Custodian"


class TradeStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    MATCHED = "MATCHED", "Matched"
    FAILED = "FAILED", "Failed"
    EXCEPTION = "EXCEPTION", "Exception"
    POTENTIAL_MATCH = "POTENTIAL_MATCH", "Potential Match"


class ExceptionType(models.TextChoices):
    MATCHED = "Matched", "Matched"
    QUANTITY_DIFFERENCE = "Quantity Difference", "Quantity Difference"
    PRICE_DIFFERENCE = "Price Difference", "Price Difference"
    SETTLEMENT_DIFFERENCE = "Settlement Difference", "Settlement Difference"
    TRADE_DATE_DIFFERENCE = "Trade Date Difference", "Trade Date Difference"
    COUNTERPARTY_DIFFERENCE = "Counterparty Difference", "Counterparty Difference"
    CURRENCY_DIFFERENCE = "Currency Difference", "Currency Difference"
    DUPLICATE_TRADE = "Duplicate Trade", "Duplicate Trade"
    MISSING_TRADE = "Missing Trade", "Missing Trade"
    INVALID_SECURITY = "Invalid Security", "Invalid Security"
    LATE_SETTLEMENT = "Late Settlement", "Late Settlement"
    VALIDATION_ERROR = "Validation Error", "Validation Error"
    POTENTIAL_MATCH = "Potential Match", "Potential Match"


class ExceptionStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    PENDING = "PENDING", "Pending"
    RESOLVED = "RESOLVED", "Resolved"


class Priority(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    CRITICAL = "CRITICAL", "Critical"


class ImportBatch(models.Model):
    name = models.CharField(max_length=120, blank=True)
    internal_file_name = models.CharField(max_length=255)
    custodian_file_name = models.CharField(max_length=255)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name or f"Import {self.pk}"


class Trade(models.Model):
    batch = models.ForeignKey(ImportBatch, related_name="trades", on_delete=models.CASCADE)
    source = models.CharField(max_length=16, choices=TradeSource.choices)
    trade_id = models.CharField(max_length=64, blank=True, db_index=True)
    portfolio = models.CharField(max_length=120, blank=True, db_index=True)
    isin = models.CharField(max_length=12, blank=True, db_index=True)
    security_name = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    price = models.DecimalField(max_digits=20, decimal_places=6, null=True, blank=True)
    trade_date = models.DateField(null=True, blank=True)
    settlement_date = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    counterparty = models.CharField(max_length=120, blank=True, db_index=True)
    status = models.CharField(
        max_length=32, choices=TradeStatus.choices, default=TradeStatus.PENDING
    )
    validation_errors = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["batch", "source", "trade_id"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.source} {self.trade_id or 'missing-id'}"


class ReconciliationRun(models.Model):
    batch = models.ForeignKey(ImportBatch, related_name="runs", on_delete=models.CASCADE)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    total_internal = models.PositiveIntegerField(default=0)
    total_custodian = models.PositiveIntegerField(default=0)
    matched_count = models.PositiveIntegerField(default=0)
    exception_count = models.PositiveIntegerField(default=0)
    potential_match_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Run {self.pk} for {self.batch_id}"


class TradeException(models.Model):
    run = models.ForeignKey(
        ReconciliationRun, related_name="exceptions", null=True, blank=True, on_delete=models.CASCADE
    )
    batch = models.ForeignKey(ImportBatch, related_name="exceptions", on_delete=models.CASCADE)
    trade = models.ForeignKey(
        Trade, related_name="exceptions", null=True, blank=True, on_delete=models.SET_NULL
    )
    paired_trade = models.ForeignKey(
        Trade,
        related_name="paired_exceptions",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    exception_type = models.CharField(max_length=64, choices=ExceptionType.choices)
    description = models.TextField()
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(
        max_length=16, choices=ExceptionStatus.choices, default=ExceptionStatus.OPEN
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    confidence = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["exception_type", "status"]),
            models.Index(fields=["batch", "status"]),
        ]

    def __str__(self):
        return f"{self.exception_type} ({self.status})"


class AuditTrail(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    trade = models.ForeignKey(Trade, null=True, blank=True, on_delete=models.SET_NULL)
    exception = models.ForeignKey(
        TradeException, null=True, blank=True, on_delete=models.SET_NULL
    )
    action = models.CharField(max_length=80)
    field_name = models.CharField(max_length=80, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} at {self.created_at:%Y-%m-%d %H:%M:%S}"
