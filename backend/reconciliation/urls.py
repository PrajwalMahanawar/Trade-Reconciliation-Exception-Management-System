from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AuditTrailViewSet,
    ImportBatchViewSet,
    ReconciliationRunViewSet,
    TradeExceptionViewSet,
    TradeViewSet,
    daily_report,
    dashboard_summary,
)


router = DefaultRouter()
router.register("trades", TradeViewSet, basename="trade")
router.register("exceptions", TradeExceptionViewSet, basename="exception")
router.register("imports", ImportBatchViewSet, basename="import")
router.register("reconciliations", ReconciliationRunViewSet, basename="reconciliation")
router.register("audit", AuditTrailViewSet, basename="audit")

urlpatterns = [
    path("", include(router.urls)),
    path("dashboard/summary/", dashboard_summary, name="dashboard-summary"),
    path("reports/daily/", daily_report, name="daily-report"),
]
