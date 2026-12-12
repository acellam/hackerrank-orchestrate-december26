import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from evidence.cutoff import is_on_or_before_cutoff, is_pending_record, validate_as_of


_DATASET_DIR = Path(__file__).resolve().parents[2] / "dataset"
DEFAULT_DELIVERY_DB = _DATASET_DIR / "delivery_report.sqlite"
DEFAULT_OUTCOME_DB = _DATASET_DIR / "outcome_reports.sqlite"


@dataclass(frozen=True)
class StageCount:
    stage: str
    event: str
    confirmed_count: int
    pending_records: int


@dataclass(frozen=True)
class FunnelMetrics:
    scope_id: str
    ad_id: str
    delivery_count: int
    impressions: int
    clicks: int
    spend_usd: Decimal
    ctr: Optional[Decimal]
    confirmed_outcomes: int
    cost_per_confirmed_outcome: Optional[Decimal]
    stage_counts: Tuple[StageCount, ...]


@dataclass
class _StageAggregate:
    confirmed_count: int = 0
    pending_records: int = 0


@dataclass
class _Aggregate:
    delivery_count: int = 0
    impressions: int = 0
    clicks: int = 0
    spend_usd: Decimal = Decimal("0")
    confirmed_outcomes: int = 0
    stage_counts: Dict[Tuple[str, str], _StageAggregate] = field(
        default_factory=dict
    )


def compute_funnel_metrics(
    as_of: date,
    qualifying_event: str,
    delivery_database_path: Union[str, Path] = DEFAULT_DELIVERY_DB,
    outcome_database_path: Union[str, Path] = DEFAULT_OUTCOME_DB,
) -> List[FunnelMetrics]:
    validate_as_of(as_of)
    if not isinstance(qualifying_event, str) or not qualifying_event.strip():
        raise ValueError("qualifying_event must not be empty")
    qualifying_event = qualifying_event.strip()

    deliveries: Dict[Tuple[str, str, str], Tuple[int, int, Decimal]] = {}
    latest_reports: Dict[
        Tuple[Tuple[str, str, str], str, str], Tuple[Optional[int], Optional[date]]
    ] = {}

    with closing(sqlite3.connect(str(delivery_database_path))) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute(
            "ATTACH DATABASE ? AS outcome_db", (str(outcome_database_path),)
        )
        rows = connection.execute(
            """
            SELECT d.delivery_id, d.scope_id, d.ad_id, d.delivery_date,
                   d.impressions, d.clicks, d.spend_usd,
                   o.report_id, o.event, o.stage, o.count, o.reported_on,
                   o.settles_on
            FROM main.delivery_report AS d
            LEFT JOIN outcome_db.outcome_reports AS o
              ON o.delivery_id = d.delivery_id
             AND o.reported_on <= ?
            WHERE d.delivery_date <= ?
            ORDER BY d.scope_id, d.ad_id, d.delivery_id, o.reported_on, o.report_id
            """,
            (as_of.isoformat(), as_of.isoformat()),
        ).fetchall()

    for row in rows:
        delivery_date = date.fromisoformat(row["delivery_date"])
        if not is_on_or_before_cutoff(delivery_date, as_of):
            continue

        delivery_key = (row["scope_id"], row["ad_id"], row["delivery_id"])
        deliveries[delivery_key] = (
            row["impressions"],
            row["clicks"],
            Decimal(str(row["spend_usd"])),
        )

        if row["report_id"] is None:
            continue
        reported_on = date.fromisoformat(row["reported_on"])
        if not is_on_or_before_cutoff(reported_on, as_of):
            continue
        settles_on = (
            date.fromisoformat(row["settles_on"])
            if row["settles_on"] is not None
            else None
        )
        report_key = (delivery_key, row["stage"], row["event"])
        latest_reports[report_key] = (row["count"], settles_on)

    aggregates: Dict[Tuple[str, str], _Aggregate] = {}
    for (scope_id, ad_id, _), (impressions, clicks, spend_usd) in deliveries.items():
        aggregate = aggregates.setdefault((scope_id, ad_id), _Aggregate())
        aggregate.delivery_count += 1
        aggregate.impressions += impressions
        aggregate.clicks += clicks
        aggregate.spend_usd += spend_usd

    for (delivery_key, stage, event), (count, settles_on) in latest_reports.items():
        scope_id, ad_id, _ = delivery_key
        aggregate = aggregates[(scope_id, ad_id)]
        counts = aggregate.stage_counts.setdefault((stage, event), _StageAggregate())
        if count is None or is_pending_record(count, settles_on, as_of):
            counts.pending_records += 1
            continue

        counts.confirmed_count += count
        if stage == "outcome" and event == qualifying_event:
            aggregate.confirmed_outcomes += count

    results = []
    for (scope_id, ad_id), aggregate in sorted(aggregates.items()):
        ctr = (
            Decimal(aggregate.clicks) / Decimal(aggregate.impressions)
            if aggregate.impressions
            else None
        )
        cost_per_confirmed_outcome = (
            aggregate.spend_usd / Decimal(aggregate.confirmed_outcomes)
            if aggregate.confirmed_outcomes
            else None
        )
        stage_counts = tuple(
            StageCount(
                stage=stage,
                event=event,
                confirmed_count=counts.confirmed_count,
                pending_records=counts.pending_records,
            )
            for (stage, event), counts in sorted(aggregate.stage_counts.items())
        )
        results.append(
            FunnelMetrics(
                scope_id=scope_id,
                ad_id=ad_id,
                delivery_count=aggregate.delivery_count,
                impressions=aggregate.impressions,
                clicks=aggregate.clicks,
                spend_usd=aggregate.spend_usd,
                ctr=ctr,
                confirmed_outcomes=aggregate.confirmed_outcomes,
                cost_per_confirmed_outcome=cost_per_confirmed_outcome,
                stage_counts=stage_counts,
            )
        )
    return results
