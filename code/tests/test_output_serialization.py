import json
import unittest
from decimal import Decimal

from output.serialization import serialize_json_array


class OutputSerializationTests(unittest.TestCase):
    def test_preserves_decimal_precision_and_optional_fields(self):
        value = [{
            "ad_variant_id": "ad_01",
            "allocation_usd": Decimal("12.345678901234567890123456789"),
            "forecast": {"value": None, "confidence": Decimal("0.95")},
            "detail": "Offer\ncafé",
        }]
        encoded = serialize_json_array(value)
        decoded = json.loads(encoded, parse_float=Decimal)
        self.assertEqual(decoded, value)
        self.assertNotIn("\n", encoded)
        self.assertIn("café", encoded)
        self.assertEqual(serialize_json_array([]), "[]")

    def test_rejects_non_objects_nonfinite_numbers_and_invalid_keys(self):
        with self.assertRaisesRegex(TypeError, "array of objects"):
            serialize_json_array([1])
        for value in (Decimal("NaN"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    serialize_json_array([{"value": value}])
        with self.assertRaisesRegex(TypeError, "keys must be strings"):
            serialize_json_array([{"nested": {1: "not allowed"}}])


if __name__ == "__main__":
    unittest.main()
