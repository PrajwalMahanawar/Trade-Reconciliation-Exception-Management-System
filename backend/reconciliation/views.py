import io

import pandas as pd
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from .models import AuditTrail, ExceptionStatus, ImportBatch, ReconciliationRun, Trade, TradeException, TradeStatus
from .serializers import (
    AuditTrailSerializer,
    ImportBatchSerializer,
    ReconciliationRunSerializer,
    TradeExceptionSerializer,
    TradeSerializer,
)
from .services import build_daily_report, import_trade_files, run_reconciliation


class TradeViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TradeSerializer

    def get_queryset(self):
        queryset = Trade.objects.select_related("batch").order_by("-created_at")
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(trade_id__icontains=search)
                | Q(isin__icontains=search)
                | Q(portfolio__icontains=search)
                | Q(counterparty__icontains=search)
            )
        batch_id = self.request.query_params.get("batch")
        if batch_id:
            queryset = queryset.filter(batch_id=batch_id)
        return queryset


class TradeExceptionViewSet(viewsets.ModelViewSet):
    serializer_class = TradeExceptionSerializer

    def get_queryset(self):
        queryset = TradeException.objects.select_related("trade", "paired_trade", "batch").order_by("-created_at")
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        exception = self.get_object()
        old_status = exception.status
        exception.status = ExceptionStatus.RESOLVED
        exception.resolved_at = pd.Timestamp.utcnow().to_pydatetime()
        exception.save(update_fields=["status", "resolved_at"])
        AuditTrail.objects.create(
            user=request.user if request.user.is_authenticated else None,
            trade=exception.trade,
            exception=exception,
            action="RESOLVE_EXCEPTION",
            field_name="status",
            old_value=old_status,
            new_value=exception.status,
            reason=request.data.get("reason", ""),
        )
        return Response(self.get_serializer(exception).data)


class ImportBatchViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ImportBatch.objects.order_by("-created_at")
    serializer_class = ImportBatchSerializer

    def create(self, request):
        internal_file = request.FILES.get("internal_file")
        custodian_file = request.FILES.get("custodian_file")
        if not internal_file or not custodian_file:
            return Response(
                {"detail": "internal_file and custodian_file are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        result = import_trade_files(
            internal_file,
            custodian_file,
            user=request.user,
            name=request.data.get("name", ""),
        )
        return Response(
            {
                "batch": ImportBatchSerializer(result.batch).data,
                "internal_count": result.internal_count,
                "custodian_count": result.custodian_count,
            },
            status=status.HTTP_201_CREATED,
        )


class ReconciliationRunViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ReconciliationRun.objects.select_related("batch").order_by("-started_at")
    serializer_class = ReconciliationRunSerializer

    @action(detail=False, methods=["post"])
    def run(self, request):
        batch_id = request.data.get("batch_id")
        batch = ImportBatch.objects.filter(pk=batch_id).first() if batch_id else ImportBatch.objects.order_by("-created_at").first()
        if not batch:
            return Response({"detail": "No import batch found."}, status=status.HTTP_404_NOT_FOUND)
        run = run_reconciliation(batch)
        return Response(self.get_serializer(run).data, status=status.HTTP_201_CREATED)


class AuditTrailViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditTrail.objects.select_related("trade", "exception", "user").order_by("-created_at")
    serializer_class = AuditTrailSerializer


@api_view(["GET"])
def dashboard_summary(request):
    batch_id = request.query_params.get("batch")
    trades = Trade.objects.all()
    exceptions = TradeException.objects.all()
    if batch_id:
        trades = trades.filter(batch_id=batch_id)
        exceptions = exceptions.filter(batch_id=batch_id)

    total_trades = trades.count()
    matched = trades.filter(status=TradeStatus.MATCHED).count()
    open_exceptions = exceptions.exclude(status=ExceptionStatus.RESOLVED).count()
    resolved_exceptions = exceptions.filter(status=ExceptionStatus.RESOLVED).count()
    failed_trades = trades.filter(status=TradeStatus.FAILED).count()
    trade_volume = trades.aggregate(total=Sum("quantity"))["total"] or 0
    categories = exceptions.values("exception_type").annotate(count=Count("id")).order_by("-count")
    daily_trend = trades.extra(select={"day": "date(created_at)"}).values("day", "status").annotate(count=Count("id")).order_by("day")

    return Response(
        {
            "total_trades": total_trades,
            "matched_percent": round((matched / total_trades) * 100, 2) if total_trades else 0,
            "open_exceptions": open_exceptions,
            "resolved_exceptions": resolved_exceptions,
            "failed_trades": failed_trades,
            "trade_volume": trade_volume,
            "exception_categories": list(categories),
            "daily_trend": list(daily_trend),
        }
    )


@api_view(["GET"])
def daily_report(request):
    batch_id = request.query_params.get("batch")
    batch = ImportBatch.objects.filter(pk=batch_id).first() if batch_id else ImportBatch.objects.order_by("-created_at").first()
    if not batch:
        return Response({"detail": "No import batch found."}, status=status.HTTP_404_NOT_FOUND)

    trades, exceptions, summary = build_daily_report(batch)
    export_format = request.query_params.get("format", "csv")

    if export_format == "xlsx":
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            summary.to_excel(writer, sheet_name="Summary", index=False)
            trades.to_excel(writer, sheet_name="Trades", index=False)
            exceptions.to_excel(writer, sheet_name="Exceptions", index=False)
        output.seek(0)
        response = HttpResponse(
            output.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="daily-reconciliation-{batch.pk}.xlsx"'
        return response

    output = io.StringIO()
    trades.to_csv(output, index=False)
    response = HttpResponse(output.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="daily-reconciliation-{batch.pk}.csv"'
    return response
