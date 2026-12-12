import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Mapping, Optional, Union


REQUEST_FIELDS = (
    "case_id",
    "campaign_id",
    "question",
    "as_of",
    "decision_deadline",
    "budget_usd",
    "objective",
    "success_event",
    "outcome_value_usd",
    "incentive_cost_usd",
    "secondary_metric",
    "secondary_operator",
    "secondary_limit_pct",
)


@dataclass(frozen=True)
class RequestRecord:
    case_id: str
    campaign_id: str
    question: str
    as_of: date
    decision_deadline: date
    budget_usd: Decimal
    objective: str
    success_event: str
    outcome_value_usd: Optional[Decimal]
    incentive_cost_usd: Optional[Decimal]
    secondary_metric: str
    secondary_operator: str
    secondary_limit_pct: Decimal


def _required_text(
    row: Mapping[str, Optional[str]], field: str, source: Path, line_number: int
) -> str:
    value = row.get(field)
    if value is None or not value.strip():
        raise ValueError(
            "{}:{}: required field {!r} is empty".format(source, line_number, field)
        )
    return value.strip()


def _parse_date(value: str, field: str, source: Path, line_number: int) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            "{}:{}: field {!r} must be an ISO date, got {!r}".format(
                source, line_number, field, value
            )
        ) from exc


def _parse_decimal(value: str, field: str, source: Path, line_number: int) -> Decimal:
    if not value.strip():
        raise ValueError(
            "{}:{}: required field {!r} is empty".format(source, line_number, field)
        )
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(
            "{}:{}: field {!r} must be numeric, got {!r}".format(
                source, line_number, field, value
            )
        ) from exc
    if not result.is_finite():
        raise ValueError(
            "{}:{}: field {!r} must be finite, got {!r}".format(
                source, line_number, field, value
            )
        )
    return result


def _parse_optional_decimal(
    value: Optional[str], field: str, source: Path, line_number: int
) -> Optional[Decimal]:
    if value is None or not value.strip():
        return None
    return _parse_decimal(value, field, source, line_number)


def _parse_request(
    row: Mapping[str, Optional[str]], source: Path, line_number: int
) -> RequestRecord:
    return RequestRecord(
        case_id=_required_text(row, "case_id", source, line_number),
        campaign_id=_required_text(row, "campaign_id", source, line_number),
        question=_required_text(row, "question", source, line_number),
        as_of=_parse_date(
            _required_text(row, "as_of", source, line_number),
            "as_of",
            source,
            line_number,
        ),
        decision_deadline=_parse_date(
            _required_text(row, "decision_deadline", source, line_number),
            "decision_deadline",
            source,
            line_number,
        ),
        budget_usd=_parse_decimal(
            _required_text(row, "budget_usd", source, line_number),
            "budget_usd",
            source,
            line_number,
        ),
        objective=_required_text(row, "objective", source, line_number),
        success_event=_required_text(row, "success_event", source, line_number),
        outcome_value_usd=_parse_optional_decimal(
            row.get("outcome_value_usd"),
            "outcome_value_usd",
            source,
            line_number,
        ),
        incentive_cost_usd=_parse_optional_decimal(
            row.get("incentive_cost_usd"),
            "incentive_cost_usd",
            source,
            line_number,
        ),
        secondary_metric=_required_text(
            row, "secondary_metric", source, line_number
        ),
        secondary_operator=_required_text(
            row, "secondary_operator", source, line_number
        ),
        secondary_limit_pct=_parse_decimal(
            _required_text(row, "secondary_limit_pct", source, line_number),
            "secondary_limit_pct",
            source,
            line_number,
        ),
    )


def load_marketing_requests(
    path: Union[str, Path],
) -> List[RequestRecord]:
    source = Path(path)
    with source.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != list(REQUEST_FIELDS):
            raise ValueError(
                "{}: expected CSV columns {}, got {}".format(
                    source, list(REQUEST_FIELDS), reader.fieldnames
                )
            )

        requests = []
        seen_case_ids = set()
        for line_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(
                    "{}:{}: row has more columns than the header".format(
                        source, line_number
                    )
                )
            request = _parse_request(row, source, line_number)
            if request.case_id in seen_case_ids:
                raise ValueError(
                    "{}:{}: duplicate case_id {!r}".format(
                        source, line_number, request.case_id
                    )
                )
            seen_case_ids.add(request.case_id)
            requests.append(request)
    return requests
