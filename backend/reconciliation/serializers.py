from rest_framework import serializers

from .models import AuditTrail, ImportBatch, ReconciliationRun, Trade, TradeException


class TradeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Trade
        fields = "__all__"


class TradeExceptionSerializer(serializers.ModelSerializer):
    trade_id = serializers.CharField(source="trade.trade_id", read_only=True)
    paired_trade_id = serializers.CharField(source="paired_trade.trade_id", read_only=True)

    class Meta:
        model = TradeException
        fields = "__all__"


class ImportBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportBatch
        fields = "__all__"


class ReconciliationRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReconciliationRun
        fields = "__all__"


class AuditTrailSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditTrail
        fields = "__all__"
