import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional, Union


DEFAULT_OUTCOME_DB = (
    Path(__file__).resolve().parents[1] / "dataset" / "outcome_reports.sqlite"
)


@dataclass(frozen=True)
class OutcomeReport:
    report_id: str
    delivery_id: str
    event: str
    stage: str
    count: Optional[int]
    reported_on: date
    settles_on: Optional[date]
    measurement_definition: Optional[str]
    status: str


def load_outcome_reports(
    delivery_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_OUTCOME_DB,
) -> List[OutcomeReport]:
    if not delivery_id.strip():
        raise ValueError("delivery_id must not be empty")
    if not isinstance(as_of, date) or isinstance(as_of, datetime):
        raise TypeError("as_of must be a date")

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT report_id, delivery_id, event, stage, count, reported_on,
                   settles_on, measurement_definition
            FROM outcome_reports
            WHERE delivery_id = ?
              AND reported_on <= ?
            ORDER BY reported_on, report_id
            """,
            (delivery_id, as_of.isoformat()),
        ).fetchall()

    reports = []
    for row in rows:
        reported_on = date.fromisoformat(row["reported_on"])
        settles_on = (
            date.fromisoformat(row["settles_on"])
            if row["settles_on"] is not None
            else None
        )
        count = row["count"]
        pending = count is None or (
            settles_on is not None and settles_on > as_of
        )
        reports.append(
            OutcomeReport(
                report_id=row["report_id"],
                delivery_id=row["delivery_id"],
                event=row["event"],
                stage=row["stage"],
                count=count,
                reported_on=reported_on,
                settles_on=settles_on,
                measurement_definition=row["measurement_definition"],
                status="pending" if pending else "confirmed",
            )
        )
    return reports
