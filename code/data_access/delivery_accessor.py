import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Union

from evidence.cutoff import is_on_or_before_cutoff, validate_as_of


DEFAULT_DELIVERY_DB = (
    Path(__file__).resolve().parents[2] / "dataset" / "delivery_report.sqlite"
)


@dataclass(frozen=True)
class DeliveryRecord:
    delivery_id: str
    scope_id: str
    delivery_date: date
    impressions: int
    clicks: int
    interactions: Optional[int]
    video_starts: Optional[int]
    spend_usd: Decimal
    ad_id: str


def delivery_from_row(row: sqlite3.Row) -> DeliveryRecord:
    return DeliveryRecord(
        delivery_id=row["delivery_id"],
        scope_id=row["scope_id"],
        delivery_date=date.fromisoformat(row["delivery_date"]),
        impressions=row["impressions"],
        clicks=row["clicks"],
        interactions=row["interactions"],
        video_starts=row["video_starts"],
        spend_usd=Decimal(str(row["spend_usd"])),
        ad_id=row["ad_id"],
    )


def load_deliveries(
    scope_id: str,
    ad_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_DELIVERY_DB,
) -> List[DeliveryRecord]:
    if not scope_id.strip():
        raise ValueError("scope_id must not be empty")
    if not ad_id.strip():
        raise ValueError("ad_id must not be empty")
    validate_as_of(as_of)

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT delivery_id, scope_id, delivery_date, impressions, clicks,
                   interactions, video_starts, spend_usd, ad_id
            FROM delivery_report
            WHERE scope_id = ?
              AND ad_id = ?
            ORDER BY delivery_date, delivery_id
            """,
            (scope_id, ad_id),
        ).fetchall()

    deliveries = [delivery_from_row(row) for row in rows]
    return [
        delivery
        for delivery in deliveries
        if is_on_or_before_cutoff(delivery.delivery_date, as_of)
    ]
