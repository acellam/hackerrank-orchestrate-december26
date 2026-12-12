import sqlite3
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Union


DEFAULT_SCOPES_DB = Path(__file__).resolve().parents[2] / "dataset" / "case_scopes.sqlite"


@dataclass(frozen=True)
class ScopeRecord:
    scope_id: str
    case_id: str
    country: str
    region: Optional[str]
    audience: str
    platform: str
    channel: str
    device: Optional[str]
    os: Optional[str]
    language: Optional[str]
    age_band: Optional[str]
    eligible: bool
    max_spend_usd: Optional[Decimal]


def _scope_from_row(row: sqlite3.Row) -> ScopeRecord:
    eligible_value = row["eligible"]
    if eligible_value not in (0, 1):
        raise ValueError(
            "scope {!r} has invalid eligibility {!r}".format(
                row["scope_id"], eligible_value
            )
        )

    max_spend = row["max_spend_usd"]
    return ScopeRecord(
        scope_id=row["scope_id"],
        case_id=row["case_id"],
        country=row["country"],
        region=row["region"],
        audience=row["audience"],
        platform=row["platform"],
        channel=row["channel"],
        device=row["device"],
        os=row["os"],
        language=row["language"],
        age_band=row["age_band"],
        eligible=bool(eligible_value),
        max_spend_usd=Decimal(str(max_spend)) if max_spend is not None else None,
    )


def load_scopes_for_case(
    case_id: str, database_path: Union[str, Path] = DEFAULT_SCOPES_DB
) -> List[ScopeRecord]:
    if not case_id.strip():
        raise ValueError("case_id must not be empty")

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT scope_id, case_id, country, region, audience, platform, channel,
                   device, os, language, age_band, eligible, max_spend_usd
            FROM case_scopes
            WHERE case_id = ?
            ORDER BY scope_id
            """,
            (case_id,),
        ).fetchall()

    if not rows:
        raise LookupError("no scopes found for case_id {!r}".format(case_id))
    return [_scope_from_row(row) for row in rows]
