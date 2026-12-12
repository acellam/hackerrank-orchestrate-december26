import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import List, Optional, Union

from evidence.cutoff import is_on_or_before_cutoff, is_pending_record, validate_as_of


DEFAULT_SECONDARY_DB = (
    Path(__file__).resolve().parents[2] / "dataset" / "secondary_reports.sqlite"
)


@dataclass(frozen=True)
class SecondaryReport:
    report_id: str
    delivery_id: str
    metric: str
    numerator: Optional[int]
    denominator: int
    window_days: int
    reported_on: date
    settles_on: Optional[date]
    status: str


def load_secondary_reports(
    delivery_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_SECONDARY_DB,
) -> List[SecondaryReport]:
    if not delivery_id.strip():
        raise ValueError("delivery_id must not be empty")
    validate_as_of(as_of)

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT report_id, delivery_id, metric, numerator, denominator,
                   window_days, reported_on, settles_on
            FROM secondary_reports
            WHERE delivery_id = ?
            ORDER BY reported_on, report_id
            """,
            (delivery_id,),
        ).fetchall()

    reports = []
    for row in rows:
        reported_on = date.fromisoformat(row["reported_on"])
        settles_on = (
            date.fromisoformat(row["settles_on"])
            if row["settles_on"] is not None
            else None
        )
        numerator = row["numerator"]
        if not is_on_or_before_cutoff(reported_on, as_of):
            continue
        reports.append(
            SecondaryReport(
                report_id=row["report_id"],
                delivery_id=row["delivery_id"],
                metric=row["metric"],
                numerator=numerator,
                denominator=row["denominator"],
                window_days=row["window_days"],
                reported_on=reported_on,
                settles_on=settles_on,
                status=(
                    "pending"
                    if is_pending_record(numerator, settles_on, as_of)
                    else "confirmed"
                ),
            )
        )
    return reports
