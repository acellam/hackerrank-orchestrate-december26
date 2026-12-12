from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterable, Optional, Tuple

from data_access.secondary_accessor import SecondaryReport
from evidence.cutoff import is_on_or_before_cutoff, is_pending_record, validate_as_of


@dataclass(frozen=True)
class SecondaryLimitResult:
    metric: str
    operator: str
    limit_pct: Decimal
    status: str
    value_pct: Optional[Decimal]
    meets_limit: Optional[bool]
    numerator: Optional[int]
    denominator: Optional[int]
    window_days: Optional[int]
    report_ids: Tuple[str, ...]
    missing_delivery_ids: Tuple[str, ...]


def evaluate_secondary_limit(
    reports: Iterable[SecondaryReport],
    delivery_ids: Iterable[str],
    metric: str,
    operator: str,
    limit_pct: Decimal,
    as_of: date,
) -> SecondaryLimitResult:
    validate_as_of(as_of)
    if not isinstance(metric, str) or not metric.strip():
        raise ValueError("metric must not be empty")
    metric = metric.strip()
    if operator not in ("<=", ">="):
        raise ValueError("unsupported secondary operator: {!r}".format(operator))
    if not isinstance(limit_pct, Decimal) or not limit_pct.is_finite():
        raise ValueError("limit_pct must be a finite Decimal")

    ids = list(delivery_ids)
    if not ids or any(not isinstance(item, str) or not item.strip() for item in ids):
        raise ValueError("delivery_ids must contain nonempty IDs")
    if len(set(ids)) != len(ids):
        raise ValueError("delivery_ids must not contain duplicates")
    selected_ids = set(ids)

    latest = {}
    for report in reports:
        if report.delivery_id not in selected_ids or report.metric != metric:
            continue
        if not is_on_or_before_cutoff(report.reported_on, as_of):
            continue
        prior = latest.get(report.delivery_id)
        if prior is not None and prior.reported_on == report.reported_on:
            raise ValueError(
                "ambiguous secondary revisions for delivery {!r} on {}".format(
                    report.delivery_id, report.reported_on
                )
            )
        if prior is None or report.reported_on > prior.reported_on:
            latest[report.delivery_id] = report

    missing = tuple(sorted(selected_ids - latest.keys()))
    selected = [latest[item] for item in sorted(latest)]
    windows = {report.window_days for report in selected}
    if len(windows) > 1:
        raise ValueError("cannot pool secondary reports with different windows")
    for report in selected:
        if report.window_days <= 0 or report.denominator < 0:
            raise ValueError("invalid secondary report {!r}".format(report.report_id))
        if (
            report.numerator is not None
            and not 0 <= report.numerator <= report.denominator
        ):
            raise ValueError("invalid secondary report {!r}".format(report.report_id))

    pending = any(
        is_pending_record(report.numerator, report.settles_on, as_of)
        for report in selected
    )
    if missing or not selected:
        status = "unavailable"
    elif pending:
        status = "pending"
    else:
        status = "confirmed"
    numerator = None
    denominator = None
    value_pct = None
    meets_limit = None
    if status == "confirmed":
        numerator = sum(
            report.numerator for report in selected if report.numerator is not None
        )
        denominator = sum(report.denominator for report in selected)
        if denominator == 0:
            status = "unavailable"
        else:
            value_pct = Decimal(numerator) * 100 / Decimal(denominator)
            limit_numerator, limit_denominator = limit_pct.as_integer_ratio()
            left = numerator * 100 * limit_denominator
            right = limit_numerator * denominator
            meets_limit = left <= right if operator == "<=" else left >= right

    return SecondaryLimitResult(
        metric=metric,
        operator=operator,
        limit_pct=limit_pct,
        status=status,
        value_pct=value_pct,
        meets_limit=meets_limit,
        numerator=numerator,
        denominator=denominator,
        window_days=next(iter(windows), None),
        report_ids=tuple(report.report_id for report in selected),
        missing_delivery_ids=missing,
    )
