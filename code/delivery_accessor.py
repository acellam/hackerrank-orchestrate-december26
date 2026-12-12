import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Union


DEFAULT_DELIVERY_DB = (
    Path(__file__).resolve().parents[1] / "dataset" / "delivery_report.sqlite"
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
    if not isinstance(as_of, date) or isinstance(as_of, datetime):
        raise TypeError("as_of must be a date")

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT delivery_id, scope_id, delivery_date, impressions, clicks,
                   interactions, video_starts, spend_usd, ad_id
            FROM delivery_report
            WHERE scope_id = ?
              AND ad_id = ?
              AND delivery_date <= ?
            ORDER BY delivery_date, delivery_id
            """,
            (scope_id, ad_id, as_of.isoformat()),
        ).fetchall()

    return [
        DeliveryRecord(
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
        for row in rows
    ]
