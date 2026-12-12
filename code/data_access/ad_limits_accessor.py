import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Union

from evidence.cutoff import is_on_or_before_cutoff, validate_as_of


DEFAULT_AD_LIMITS_DB = Path(__file__).resolve().parents[2] / "dataset" / "ad_limits.sqlite"


@dataclass(frozen=True)
class AdLimitRecord:
    limit_id: str
    scope_id: str
    ad_id: str
    max_spend_usd: Optional[Decimal]
    remaining_capacity: Optional[int]
    effective_on: date
    reported_on: date
    reason: str


def ad_limit_from_row(row: sqlite3.Row) -> AdLimitRecord:
    return AdLimitRecord(
        limit_id=row["limit_id"],
        scope_id=row["scope_id"],
        ad_id=row["ad_id"],
        max_spend_usd=(
            Decimal(str(row["max_spend_usd"]))
            if row["max_spend_usd"] is not None
            else None
        ),
        remaining_capacity=row["remaining_capacity"],
        effective_on=date.fromisoformat(row["effective_on"]),
        reported_on=date.fromisoformat(row["reported_on"]),
        reason=row["reason"],
    )


def load_ad_limits(
    scope_id: str,
    ad_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_AD_LIMITS_DB,
) -> List[AdLimitRecord]:
    if not scope_id.strip():
        raise ValueError("scope_id must not be empty")
    if not ad_id.strip():
        raise ValueError("ad_id must not be empty")
    validate_as_of(as_of)

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT limit_id, scope_id, ad_id, max_spend_usd, remaining_capacity,
                   effective_on, reported_on, reason
            FROM ad_limits
            WHERE scope_id = ?
              AND ad_id = ?
            ORDER BY effective_on, reported_on, limit_id
            """,
            (scope_id, ad_id),
        ).fetchall()

    limits = [ad_limit_from_row(row) for row in rows]
    return [
        limit
        for limit in limits
        if is_on_or_before_cutoff(limit.effective_on, as_of)
        and is_on_or_before_cutoff(limit.reported_on, as_of)
    ]
