import csv
import json
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from typing import Dict, Iterable, List, Union

from data_access.request_loader import RequestRecord


OUTPUT_FIELDS = (
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
)
JSON_FIELDS = tuple(field for field in OUTPUT_FIELDS if field.endswith("_json"))


class OutputValidationError(ValueError):
    pass


def _reject_json_constant(value: str) -> None:
    raise ValueError("invalid JSON constant {!r}".format(value))


def _money(value: object, field: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, Decimal)):
        raise ValueError("{} must be a nonnegative number".format(field))
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("{} must be a nonnegative number".format(field)) from exc
    if not result.is_finite() or result < 0:
        raise ValueError("{} must be a nonnegative finite number".format(field))
    return result


def _text(value: object, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a nonempty string".format(field))


def _scope(value: object) -> None:
    if not isinstance(value, dict):
        raise ValueError("scope must be an object")
    _text(value.get("scope_id"), "scope_id")


def _metric(value: object, secondary: bool) -> None:
    if not isinstance(value, dict):
        raise ValueError("metric must be an object")
    for field in ("name", "unit", "status"):
        _text(value.get(field), field)
    if value["status"] not in (
        "confirmed", "pending", "unavailable", "partial_window", "projected"
    ):
        raise ValueError("invalid metric status")
    if "value" not in value or (
        value["value"] is not None
        and (not isinstance(value["value"], Decimal) or not value["value"].is_finite())
    ):
        raise ValueError("metric value must be a JSON number or null")
    if value["status"] in ("pending", "unavailable") and value["value"] is not None:
        raise ValueError("pending or unavailable metric value must be null")
    if value["status"] == "confirmed" and value["value"] is None:
        raise ValueError("confirmed metric value must not be null")
    if secondary:
        if value.get("operator") not in ("<=", ">="):
            raise ValueError("invalid secondary operator")
        limit = value.get("limit")
        if not isinstance(limit, Decimal) or not limit.is_finite():
            raise ValueError("secondary limit must be a finite JSON number")
        if "meets_limit" not in value or (
            value["meets_limit"] is not None
            and not isinstance(value["meets_limit"], bool)
        ):
            raise ValueError("meets_limit must be true, false, or null")
        if value["status"] in ("pending", "unavailable") and value["meets_limit"] is not None:
            raise ValueError("pending or unavailable metric cannot establish the limit")


def _validate_object(field: str, value: dict) -> None:
    if field == "decision_metrics_json":
        _text(value.get("ad_variant_id"), "ad_variant_id")
        _scope(value.get("scope"))
        _metric(value.get("primary"), secondary=False)
        _metric(value.get("secondary"), secondary=True)
    elif field == "creative_recommendations_json":
        if "ad_variant_id" not in value:
            raise ValueError("creative recommendation requires ad_variant_id")
        if value["ad_variant_id"] is not None:
            _text(value["ad_variant_id"], "ad_variant_id")
        _text(value.get("element"), "element")
        _text(value.get("proposed_change"), "proposed_change")
    elif field == "evidence_refs_json":
        _text(value.get("source_id"), "source_id")
        _text(value.get("detail"), "detail")
    elif field == "comparisons_json":
        status = value.get("status")
        if status not in ("analyzed", "proposed"):
            raise ValueError("comparison status must be analyzed or proposed")
        if "comparison_id" not in value:
            raise ValueError("comparison requires comparison_id")
        if status == "analyzed":
            _text(value["comparison_id"], "comparison_id")
            _text(value.get("finding"), "finding")
        elif value["comparison_id"] is not None:
            raise ValueError("proposed comparison_id must be null")
        else:
            _text(value.get("decision_rule"), "decision_rule")
        for key in ("arms", "varied", "held_fixed"):
            items = value.get(key)
            if not isinstance(items, list) or not items:
                raise ValueError("{} must be a nonempty array".format(key))
            for item in items:
                _text(item, key)


def validate_output_csv(
    path: Union[str, Path], requests: Iterable[RequestRecord]
) -> None:
    expected: Dict[str, RequestRecord] = {}
    for request in requests:
        if request.case_id in expected:
            raise OutputValidationError(
                "duplicate input case_id {!r}".format(request.case_id)
            )
        expected[request.case_id] = request
    if not expected:
        raise OutputValidationError("no input requests to validate")

    errors: List[str] = []
    seen = set()
    with Path(path).open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(OUTPUT_FIELDS):
            raise OutputValidationError(
                "output header does not match the required columns"
            )
        for line, row in enumerate(reader, start=2):
            case_id = row.get("case_id")
            label = "row {} ({!r})".format(line, case_id)
            if None in row or any(value is None for value in row.values()):
                errors.append("{}: incorrect number of columns".format(label))
                continue
            if not case_id or case_id not in expected:
                errors.append("{}: unknown case_id".format(label))
                continue
            if case_id in seen:
                errors.append("{}: duplicate case_id".format(label))
                continue
            seen.add(case_id)
            if not row["rationale"].strip():
                errors.append("{}: rationale must not be empty".format(label))

            parsed = {}
            for field in JSON_FIELDS:
                try:
                    value = json.loads(
                        row[field],
                        parse_int=Decimal,
                        parse_float=Decimal,
                        parse_constant=_reject_json_constant,
                    )
                    if not isinstance(value, list) or not all(
                        isinstance(item, dict) for item in value
                    ):
                        raise ValueError("must be an array of objects")
                    for item in value:
                        _validate_object(field, item)
                    parsed[field] = value
                except (ValueError, TypeError) as exc:
                    errors.append("{}: {}: {}".format(label, field, exc))
            if "allocations_json" not in parsed:
                continue
            try:
                unallocated = _money(
                    row["unallocated_budget_usd"], "unallocated_budget_usd"
                )
                amounts = []
                for allocation in parsed["allocations_json"]:
                    _text(allocation.get("ad_variant_id"), "ad_variant_id")
                    _scope(allocation.get("scope"))
                    amount = allocation.get("allocation_usd")
                    if not isinstance(amount, Decimal):
                        raise ValueError("allocation_usd must be a JSON number")
                    amounts.append(_money(amount, "allocation_usd"))
                total = sum((Fraction(amount) for amount in amounts), Fraction(0))
                total += Fraction(unallocated)
                if total != Fraction(expected[case_id].budget_usd):
                    raise ValueError(
                        "allocations and unallocated budget do not reconcile"
                    )
            except ValueError as exc:
                errors.append("{}: {}".format(label, exc))

    missing = sorted(expected.keys() - seen)
    if missing:
        errors.append("missing case_ids: {}".format(", ".join(missing)))
    if errors:
        raise OutputValidationError("\n".join(errors))
