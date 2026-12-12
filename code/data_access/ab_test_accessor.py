import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import List, Union

from evidence.cutoff import is_on_or_before_cutoff, validate_as_of


DEFAULT_AB_TESTS_DB = (
    Path(__file__).resolve().parents[2] / "dataset" / "ab_tests.sqlite"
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


def ab_test_from_row(row: sqlite3.Row) -> ABTestRecord:
    return ABTestRecord(
        comparison_id=row["comparison_id"],
        arm_id=row["arm_id"],
        delivery_id=row["delivery_id"],
        assignment_method=row["assignment_method"],
        changed_element=row["changed_element"],
        held_fixed=row["held_fixed"],
        reported_on=date.fromisoformat(row["reported_on"]),
    )


def load_comparison_arms(
    comparison_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_AB_TESTS_DB,
) -> List[ABTestRecord]:
    if not comparison_id.strip():
        raise ValueError("comparison_id must not be empty")
    validate_as_of(as_of)

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT comparison_id, arm_id, delivery_id, assignment_method,
                   changed_element, held_fixed, reported_on
            FROM ab_tests
            WHERE comparison_id = ?
            ORDER BY arm_id, delivery_id
            """,
            (comparison_id,),
        ).fetchall()

    comparisons = [ab_test_from_row(row) for row in rows]
    return [
        comparison
        for comparison in comparisons
        if is_on_or_before_cutoff(comparison.reported_on, as_of)
    ]
