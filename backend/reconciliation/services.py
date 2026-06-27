from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
import io
import re

import pandas as pd
from django.db import transaction
from django.utils import timezone

from .models import (
    AuditTrail,
    ExceptionType,
    ImportBatch,
    Priority,
    ReconciliationRun,
    Trade,
    TradeException,
    TradeSource,
    TradeStatus,
)


REQUIRED_COLUMNS = [
    "trade_id",
    "portfolio",
    "isin",
    "security_name",
    "quantity",
    "price",
    "trade_date",
    "settlement_date",
    "currency",
    "counterparty",
]

ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


@dataclass(frozen=True)
class UploadResult:
    batch: ImportBatch
    internal_count: int
    custodian_count: int


def _clean_value(value):
    if pd.isna(value):
        return ""
    return str(value).strip()


def _decimal_or_none(value):
    raw = _clean_value(value)
    if raw == "":
        return None
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError):
        return None


def _date_or_none(value):
    raw = _clean_value(value)
    if raw == "":
        return None
    parsed = pd.to_datetime(raw, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def _normalize_columns(frame):
    frame = frame.copy()
    frame.columns = [str(column).strip().lower().replace(" ", "_") for column in frame.columns]
    for column in REQUIRED_COLUMNS:
        if column not in frame.columns:
            frame[column] = ""
    return frame[REQUIRED_COLUMNS]


def _read_csv(uploaded_file):
    content = uploaded_file.read()
    uploaded_file.seek(0)
    return pd.read_csv(io.BytesIO(content), dtype=str).fillna("")


def validate_trade_payload(payload, duplicate_ids):
    errors = []
    trade_id = payload["trade_id"]
    isin = payload["isin"]
    quantity = payload["quantity"]
    price = payload["price"]
    settlement_date = payload["settlement_date"]

    if not trade_id:
        errors.append("Missing Trade ID")
    if trade_id and duplicate_ids[trade_id] > 1:
        errors.append("Duplicate Trade ID")
    if not isin or not ISIN_RE.match(isin):
        errors.append("Invalid ISIN")
    if quantity is None:
        errors.append("Missing Quantity")
    elif quantity < 0:
        errors.append("Negative Quantity")
    if price is None or price <= 0:
        errors.append("Invalid Price")
    if settlement_date is None:
        errors.append("Missing Settlement Date")

    return errors


def _create_trades(batch, source, frame):
    frame = _normalize_columns(frame)
    duplicate_ids = Counter(_clean_value(row.trade_id) for row in frame.itertuples() if _clean_value(row.trade_id))
    trades = []

    for row in frame.itertuples():
        payload = {
            "trade_id": _clean_value(row.trade_id),
            "portfolio": _clean_value(row.portfolio),
            "isin": _clean_value(row.isin).upper(),
            "security_name": _clean_value(row.security_name),
            "quantity": _decimal_or_none(row.quantity),
            "price": _decimal_or_none(row.price),
            "trade_date": _date_or_none(row.trade_date),
            "settlement_date": _date_or_none(row.settlement_date),
            "currency": _clean_value(row.currency).upper(),
            "counterparty": _clean_value(row.counterparty),
        }
        errors = validate_trade_payload(payload, duplicate_ids)
        trades.append(
            Trade(
                batch=batch,
                source=source,
                status=TradeStatus.FAILED if errors else TradeStatus.PENDING,
                validation_errors=errors,
                **payload,
            )
        )

    Trade.objects.bulk_create(trades)
    created = list(Trade.objects.filter(batch=batch, source=source))
    validation_exceptions = []
    for trade in created:
        for error in trade.validation_errors:
            validation_exceptions.append(
                TradeException(
                    batch=batch,
                    trade=trade,
                    exception_type=ExceptionType.DUPLICATE_TRADE
                    if error == "Duplicate Trade ID"
                    else ExceptionType.INVALID_SECURITY
                    if error == "Invalid ISIN"
                    else ExceptionType.VALIDATION_ERROR,
                    description=f"{source} trade {trade.trade_id or '(missing id)'} failed validation: {error}",
                    priority=Priority.HIGH if error in {"Duplicate Trade ID", "Invalid ISIN"} else Priority.MEDIUM,
                )
            )
    TradeException.objects.bulk_create(validation_exceptions)
    return len(created)


@transaction.atomic
def import_trade_files(internal_file, custodian_file, user=None, name="") -> UploadResult:
    batch = ImportBatch.objects.create(
        name=name,
        internal_file_name=getattr(internal_file, "name", "internal.csv"),
        custodian_file_name=getattr(custodian_file, "name", "custodian.csv"),
        created_by=user if user and user.is_authenticated else None,
    )
    internal_count = _create_trades(batch, TradeSource.INTERNAL, _read_csv(internal_file))
    custodian_count = _create_trades(batch, TradeSource.CUSTODIAN, _read_csv(custodian_file))
    AuditTrail.objects.create(user=batch.created_by, action="IMPORT_BATCH", reason=f"Imported batch {batch.pk}")
    return UploadResult(batch=batch, internal_count=internal_count, custodian_count=custodian_count)


def _trade_key(trade):
    return trade.trade_id


def _fuzzy_confidence(left, right):
    score = 0
    total = 0
    for field, weight in [("isin", 35), ("quantity", 25), ("price", 25), ("currency", 10)]:
        total += weight
        if getattr(left, field) == getattr(right, field):
            score += weight
    if left.counterparty and right.counterparty:
        total += 5
        score += 5 * SequenceMatcher(None, left.counterparty.lower(), right.counterparty.lower()).ratio()
    return round((score / total) * 100, 2) if total else 0


def _create_exception(run, trade, paired_trade, exception_type, description, priority=Priority.MEDIUM, confidence=None):
    return TradeException.objects.create(
        run=run,
        batch=run.batch,
        trade=trade,
        paired_trade=paired_trade,
        exception_type=exception_type,
        description=description,
        priority=priority,
        confidence=confidence,
    )


def _compare_pair(run, internal, custodian):
    differences = []
    checks = [
        ("isin", ExceptionType.INVALID_SECURITY, "ISIN differs"),
        ("quantity", ExceptionType.QUANTITY_DIFFERENCE, "Quantity differs"),
        ("price", ExceptionType.PRICE_DIFFERENCE, "Price differs"),
        ("trade_date", ExceptionType.TRADE_DATE_DIFFERENCE, "Trade date differs"),
        ("settlement_date", ExceptionType.SETTLEMENT_DIFFERENCE, "Settlement date differs"),
        ("currency", ExceptionType.CURRENCY_DIFFERENCE, "Currency differs"),
        ("counterparty", ExceptionType.COUNTERPARTY_DIFFERENCE, "Counterparty differs"),
    ]
    for field, exception_type, label in checks:
        if getattr(internal, field) != getattr(custodian, field):
            differences.append((exception_type, f"{label}: internal={getattr(internal, field)} custodian={getattr(custodian, field)}"))

    if not differences:
        Trade.objects.filter(pk__in=[internal.pk, custodian.pk]).update(status=TradeStatus.MATCHED)
        return 1, 0

    Trade.objects.filter(pk__in=[internal.pk, custodian.pk]).update(status=TradeStatus.EXCEPTION)
    for exception_type, description in differences:
        _create_exception(
            run,
            internal,
            custodian,
            exception_type,
            f"Trade {internal.trade_id}: {description}",
            Priority.HIGH if exception_type in {ExceptionType.QUANTITY_DIFFERENCE, ExceptionType.PRICE_DIFFERENCE} else Priority.MEDIUM,
        )
    return 0, len(differences)


@transaction.atomic
def run_reconciliation(batch):
    TradeException.objects.filter(batch=batch, run__isnull=False).delete()
    Trade.objects.filter(batch=batch, status__in=[TradeStatus.MATCHED, TradeStatus.EXCEPTION, TradeStatus.POTENTIAL_MATCH]).update(
        status=TradeStatus.PENDING
    )

    internal = list(Trade.objects.filter(batch=batch, source=TradeSource.INTERNAL).exclude(status=TradeStatus.FAILED))
    custodian = list(Trade.objects.filter(batch=batch, source=TradeSource.CUSTODIAN).exclude(status=TradeStatus.FAILED))
    run = ReconciliationRun.objects.create(batch=batch, total_internal=len(internal), total_custodian=len(custodian))

    custodian_by_id = {trade.trade_id: trade for trade in custodian if trade.trade_id}
    matched_custodian_ids = set()
    matched_count = 0
    exception_count = 0

    for internal_trade in internal:
        match = custodian_by_id.get(_trade_key(internal_trade))
        if match:
            pair_matched, pair_exceptions = _compare_pair(run, internal_trade, match)
            matched_count += pair_matched
            exception_count += pair_exceptions
            matched_custodian_ids.add(match.pk)

    unmatched_internal = [trade for trade in internal if trade.status == TradeStatus.PENDING]
    unmatched_custodian = [trade for trade in custodian if trade.pk not in matched_custodian_ids]
    potential_count = 0

    for internal_trade in list(unmatched_internal):
        best = None
        best_score = 0
        for custodian_trade in unmatched_custodian:
            score = _fuzzy_confidence(internal_trade, custodian_trade)
            if score > best_score:
                best = custodian_trade
                best_score = score
        if best and best_score >= 95:
            Trade.objects.filter(pk__in=[internal_trade.pk, best.pk]).update(status=TradeStatus.POTENTIAL_MATCH)
            _create_exception(
                run,
                internal_trade,
                best,
                ExceptionType.POTENTIAL_MATCH,
                f"Potential match at {best_score}% confidence: internal {internal_trade.trade_id or '(missing id)'} to custodian {best.trade_id or '(missing id)'}",
                Priority.LOW,
                Decimal(str(best_score)),
            )
            matched_custodian_ids.add(best.pk)
            potential_count += 1

    for internal_trade in Trade.objects.filter(batch=batch, source=TradeSource.INTERNAL, status=TradeStatus.PENDING):
        internal_trade.status = TradeStatus.EXCEPTION
        internal_trade.save(update_fields=["status", "updated_at"])
        _create_exception(
            run,
            internal_trade,
            None,
            ExceptionType.MISSING_TRADE,
            f"Missing Custodian Trade for internal trade {internal_trade.trade_id}",
            Priority.HIGH,
        )
        exception_count += 1

    for custodian_trade in Trade.objects.filter(batch=batch, source=TradeSource.CUSTODIAN, status=TradeStatus.PENDING):
        custodian_trade.status = TradeStatus.EXCEPTION
        custodian_trade.save(update_fields=["status", "updated_at"])
        _create_exception(
            run,
            custodian_trade,
            None,
            ExceptionType.MISSING_TRADE,
            f"Missing Internal Trade for custodian trade {custodian_trade.trade_id}",
            Priority.HIGH,
        )
        exception_count += 1

    late_trades = Trade.objects.filter(batch=batch, settlement_date__lt=date.today(), status__in=[TradeStatus.PENDING, TradeStatus.EXCEPTION])
    for trade in late_trades:
        _create_exception(
            run,
            trade,
            None,
            ExceptionType.LATE_SETTLEMENT,
            f"Trade {trade.trade_id} has settlement date {trade.settlement_date} before today.",
            Priority.MEDIUM,
        )

    run.matched_count = matched_count
    run.exception_count = TradeException.objects.filter(batch=batch, run=run).count()
    run.potential_match_count = potential_count
    run.completed_at = timezone.now()
    run.save()
    AuditTrail.objects.create(action="RUN_RECONCILIATION", reason=f"Reconciled batch {batch.pk}")
    return run


def build_daily_report(batch):
    trades = Trade.objects.filter(batch=batch).values(
        "source",
        "trade_id",
        "portfolio",
        "isin",
        "quantity",
        "price",
        "trade_date",
        "settlement_date",
        "currency",
        "counterparty",
        "status",
    )
    exceptions = TradeException.objects.filter(batch=batch).values(
        "exception_type",
        "description",
        "priority",
        "status",
        "confidence",
        "created_at",
        "resolved_at",
    )
    summary = (
        Trade.objects.filter(batch=batch)
        .values("status")
        .order_by("status")
    )
    summary_frame = pd.DataFrame(list(summary))
    if not summary_frame.empty:
        summary_frame = summary_frame.groupby("status").size().reset_index(name="count")
    return pd.DataFrame(list(trades)), pd.DataFrame(list(exceptions)), summary_frame
