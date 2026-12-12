import json
from decimal import Decimal
from typing import Dict, List


def _encode(value: object) -> str:
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("JSON numbers must be finite")
        return str(value)
    if value is None or isinstance(value, (str, bool, int, float)):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    if isinstance(value, list):
        return "[" + ",".join(_encode(item) for item in value) + "]"
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise TypeError("JSON object keys must be strings")
        return "{" + ",".join(
            "{}:{}".format(_encode(key), _encode(item))
            for key, item in value.items()
        ) + "}"
    raise TypeError("unsupported JSON value type: {}".format(type(value).__name__))


def serialize_json_array(items: List[Dict[str, object]]) -> str:
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise TypeError("JSON field must be an array of objects")
    return _encode(items)
