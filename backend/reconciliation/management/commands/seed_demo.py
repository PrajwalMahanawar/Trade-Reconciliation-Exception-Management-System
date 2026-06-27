from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from reconciliation.services import import_trade_files, run_reconciliation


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


class Command(BaseCommand):
    help = "Seed the database with the sample reconciliation scenario."

    def handle(self, *args, **options):
        result = import_trade_files(
            ContentFile(INTERNAL_CSV.encode("utf-8"), name="internal-demo.csv"),
            ContentFile(CUSTODIAN_CSV.encode("utf-8"), name="custodian-demo.csv"),
            name="Demo reconciliation",
        )
        run = run_reconciliation(result.batch)
        self.stdout.write(
            self.style.SUCCESS(
                f"Imported batch {result.batch.pk}: matched={run.matched_count}, exceptions={run.exception_count}"
            )
        )
