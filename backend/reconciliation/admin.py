from django.contrib import admin

from .models import AuditTrail, ImportBatch, ReconciliationRun, Trade, TradeException


@admin.register(Trade)
class TradeAdmin(admin.ModelAdmin):
    list_display = ("trade_id", "source", "isin", "quantity", "price", "status", "batch")
    list_filter = ("source", "status", "currency")
    search_fields = ("trade_id", "isin", "portfolio", "counterparty")


@admin.register(TradeException)
class TradeExceptionAdmin(admin.ModelAdmin):
    list_display = ("exception_type", "status", "priority", "trade", "paired_trade", "created_at")
    list_filter = ("exception_type", "status", "priority")
    search_fields = ("trade__trade_id", "trade__isin", "description")


admin.site.register(ImportBatch)
admin.site.register(ReconciliationRun)
admin.site.register(AuditTrail)
