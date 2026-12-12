import csv
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from data_access.request_loader import REQUEST_FIELDS, load_marketing_requests


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def valid_request_row():
    row = {field: "value" for field in REQUEST_FIELDS}
    row.update(
        as_of="2026-06-05",
        decision_deadline="2026-06-07",
        budget_usd="100",
        outcome_value_usd="",
        incentive_cost_usd="",
        secondary_limit_pct="10",
    )
    return row


class RequestLoaderTests(unittest.TestCase):
    def test_loads_scored_requests_with_typed_values(self):
        requests = load_marketing_requests(
            REPOSITORY_ROOT / "dataset" / "marketing_requests.csv"
        )

        self.assertEqual(len(requests), 500)
        self.assertEqual(requests[0].case_id, "case_36")
        self.assertEqual(requests[0].as_of, date(2026, 12, 16))
        self.assertEqual(requests[0].budget_usd, Decimal("125"))
        self.assertIsNone(requests[0].outcome_value_usd)
        self.assertEqual(requests[0].secondary_limit_pct, Decimal("6"))
        priced_request = next(
            request for request in requests if request.incentive_cost_usd is not None
        )
        self.assertEqual(priced_request.incentive_cost_usd, Decimal("0.55"))

    def test_loads_sample_requests_and_optional_objective_values(self):
        requests = load_marketing_requests(
            REPOSITORY_ROOT / "dataset" / "sample_marketing_requests.csv"
        )

        self.assertEqual(len(requests), 37)
        net_value_request = next(
            request for request in requests if request.objective == "net_value"
        )
        self.assertEqual(net_value_request.outcome_value_usd, Decimal("26.0"))
        self.assertIsNone(net_value_request.incentive_cost_usd)

    def test_rejects_unexpected_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "requests.csv"
            path.write_text("case_id,question\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "expected CSV columns"):
                load_marketing_requests(path)

    def test_reports_invalid_numeric_field_and_source_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "requests.csv"
            row = valid_request_row()
            row["budget_usd"] = "not-a-number"
            with path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=REQUEST_FIELDS)
                writer.writeheader()
                writer.writerow(row)

            with self.assertRaisesRegex(
                ValueError, r"requests.csv:2: field 'budget_usd' must be numeric"
            ):
                load_marketing_requests(path)

    def test_rejects_duplicate_case_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "requests.csv"
            row = valid_request_row()
            with path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=REQUEST_FIELDS)
                writer.writeheader()
                writer.writerow(row)
                writer.writerow(row)

            with self.assertRaisesRegex(ValueError, "duplicate case_id"):
                load_marketing_requests(path)


if __name__ == "__main__":
    unittest.main()
