from datetime import date, datetime
from typing import Optional


def _validate_date(value: date, field_name: str) -> None:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise TypeError("{} must be a date".format(field_name))


def validate_as_of(as_of: date) -> None:
    _validate_date(as_of, "as_of")


def is_on_or_before_cutoff(record_date: date, as_of: date) -> bool:
    _validate_date(record_date, "record_date")
    validate_as_of(as_of)
    return record_date <= as_of


def is_pending_record(
    count: Optional[int], settles_on: Optional[date], as_of: date
) -> bool:
    validate_as_of(as_of)
    if settles_on is not None:
        _validate_date(settles_on, "settles_on")
    if count is None:
        return True
    return settles_on is not None and not is_on_or_before_cutoff(settles_on, as_of)
