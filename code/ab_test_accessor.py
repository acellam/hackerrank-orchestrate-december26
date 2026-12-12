import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import List, Union


DEFAULT_AB_TESTS_DB = (
    Path(__file__).resolve().parents[1] / "dataset" / "ab_tests.sqlite"
)


@dataclass(frozen=True)
class ABTestRecord:
    comparison_id: str
    arm_id: str
    delivery_id: str
    assignment_method: str
    changed_element: str
    held_fixed: str
    reported_on: date


def load_comparison_arms(
    comparison_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_AB_TESTS_DB,
) -> List[ABTestRecord]:
    if not comparison_id.strip():
        raise ValueError("comparison_id must not be empty")
    if not isinstance(as_of, date) or isinstance(as_of, datetime):
        raise TypeError("as_of must be a date")

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT comparison_id, arm_id, delivery_id, assignment_method,
                   changed_element, held_fixed, reported_on
            FROM ab_tests
            WHERE comparison_id = ?
              AND reported_on <= ?
            ORDER BY arm_id, delivery_id
            """,
            (comparison_id, as_of.isoformat()),
        ).fetchall()

    return [
        ABTestRecord(
            comparison_id=row["comparison_id"],
            arm_id=row["arm_id"],
            delivery_id=row["delivery_id"],
            assignment_method=row["assignment_method"],
            changed_element=row["changed_element"],
            held_fixed=row["held_fixed"],
            reported_on=date.fromisoformat(row["reported_on"]),
        )
        for row in rows
    ]
