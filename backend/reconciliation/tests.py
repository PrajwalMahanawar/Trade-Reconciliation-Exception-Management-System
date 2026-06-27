from django.core.files.base import ContentFile
from django.test import TestCase

from .models import ExceptionType, Trade, TradeException, TradeStatus
from .services import import_trade_files, run_reconciliation


INTERNAL_CSV = """trade_id,portfolio,isin,security_name,quantity,price,trade_date,settlement_date,currency,counterparty
1001,Alpha,US0000000001,US Treasury,100,25.30,2026-06-24,2026-06-28,USD,Goldman Sachs
1002,Alpha,US0000000002,Apple Inc,200,16.10,2026-06-24,2026-06-28,USD,Morgan Stanley
1003,Beta,US0000000003,Microsoft Corp,50,30.00,2026-06-24,2026-06-28,USD,JP Morgan
"""

CUSTODIAN_CSV = """trade_id,portfolio,isin,security_name,quantity,price,trade_date,settlement_date,currency,counterparty
1001,Alpha,US0000000001,US Treasury,100,25.30,2026-06-24,2026-06-28,USD,Goldman Sachs
1002,Alpha,US0000000002,Apple Inc,180,16.10,2026-06-24,2026-06-28,USD,Morgan Stanley
1004,Gamma,US0000000004,Nvidia Corp,70,11.20,2026-06-24,2026-06-28,USD,Citi
"""


class ReconciliationEngineTests(TestCase):
    def test_sample_scenario_classifies_expected_exceptions(self):
        result = import_trade_files(
            ContentFile(INTERNAL_CSV.encode("utf-8"), name="internal.csv"),
            ContentFile(CUSTODIAN_CSV.encode("utf-8"), name="custodian.csv"),
        )

        run = run_reconciliation(result.batch)

        self.assertEqual(run.matched_count, 1)
        self.assertEqual(Trade.objects.filter(trade_id="1001", status=TradeStatus.MATCHED).count(), 2)
        self.assertTrue(
            TradeException.objects.filter(
                exception_type=ExceptionType.QUANTITY_DIFFERENCE,
                description__icontains="1002",
            ).exists()
        )
        self.assertTrue(
            TradeException.objects.filter(
                exception_type=ExceptionType.MISSING_TRADE,
                description__icontains="Missing Custodian Trade",
            ).exists()
        )
        self.assertTrue(
            TradeException.objects.filter(
                exception_type=ExceptionType.MISSING_TRADE,
                description__icontains="Missing Internal Trade",
            ).exists()
        )

    def test_validation_flags_invalid_trade(self):
        bad_internal = """trade_id,portfolio,isin,security_name,quantity,price,trade_date,settlement_date,currency,counterparty
,Alpha,BAD,Unknown,-10,0,2026-06-24,,USD,Broker
"""
        result = import_trade_files(
            ContentFile(bad_internal.encode("utf-8"), name="bad.csv"),
            ContentFile(CUSTODIAN_CSV.encode("utf-8"), name="custodian.csv"),
        )

        failed = Trade.objects.filter(batch=result.batch, status=TradeStatus.FAILED).first()

        self.assertIsNotNone(failed)
        self.assertIn("Missing Trade ID", failed.validation_errors)
        self.assertIn("Invalid ISIN", failed.validation_errors)
        self.assertIn("Negative Quantity", failed.validation_errors)
        self.assertIn("Invalid Price", failed.validation_errors)
        self.assertIn("Missing Settlement Date", failed.validation_errors)
