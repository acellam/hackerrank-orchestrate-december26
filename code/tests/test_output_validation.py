import csv
import json
import tempfile
import unittest
from pathlib import Path

from data_access.request_loader import load_marketing_requests
from output.validation import OutputValidationError, validate_output_csv


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class OutputValidationTests(unittest.TestCase):
    def setUp(self):
        self.requests = load_marketing_requests(DATASET / "sample_marketing_requests.csv")
        with (DATASET / "sample_output.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.fields = reader.fieldnames
            self.rows = list(reader)

    def validate_rows(self, rows, fields=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "output.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields or self.fields)
                writer.writeheader()
                writer.writerows(rows)
            validate_output_csv(path, self.requests)

    def test_accepts_all_worked_sample_rows(self):
        validate_output_csv(DATASET / "sample_output.csv", self.requests)

    def test_rejects_duplicate_and_missing_case_ids(self):
        self.rows[-1] = dict(self.rows[0])
        with self.assertRaisesRegex(OutputValidationError, "duplicate case_id"):
            self.validate_rows(self.rows)
        with self.assertRaisesRegex(OutputValidationError, "missing case_ids"):
            self.validate_rows(self.rows[:-1])

    def test_rejects_non_object_json_and_nonfinite_amount(self):
        self.rows[0]["evidence_refs_json"] = "[1]"
        self.rows[0]["allocations_json"] = '[{"ad_variant_id":"ad","scope":{"scope_id":"s"},"allocation_usd":NaN}]'
        with self.assertRaises(OutputValidationError) as error:
            self.validate_rows(self.rows)
        self.assertIn("evidence_refs_json", str(error.exception))
        self.assertIn("allocations_json", str(error.exception))

    def test_rejects_objects_without_required_evidence_and_metric_fields(self):
        self.rows[0]["evidence_refs_json"] = '[{"source_id":"report"}]'
        self.rows[0]["decision_metrics_json"] = '[{"ad_variant_id":"ad"}]'
        with self.assertRaises(OutputValidationError) as error:
            self.validate_rows(self.rows)
        self.assertIn("detail", str(error.exception))
        self.assertIn("scope", str(error.exception))

    def test_rejects_budget_mismatch_and_string_allocation(self):
        self.rows[0]["unallocated_budget_usd"] = "0"
        with self.assertRaisesRegex(OutputValidationError, "do not reconcile"):
            self.validate_rows(self.rows)
        self.rows[0]["allocations_json"] = '[{"ad_variant_id":"ad","scope":{"scope_id":"s"},"allocation_usd":"10"}]'
        with self.assertRaisesRegex(OutputValidationError, "JSON number"):
            self.validate_rows(self.rows)

    def test_detects_budget_difference_beyond_decimal_context_precision(self):
        self.rows[0]["allocations_json"] = (
            '[{"ad_variant_id":"ad","scope":{"scope_id":"s"},'
            '"allocation_usd":179.9999999999999999999999999999}]'
        )
        self.rows[0]["unallocated_budget_usd"] = "0"
        with self.assertRaisesRegex(OutputValidationError, "do not reconcile"):
            self.validate_rows(self.rows)

    def test_rejects_pending_metric_with_a_value_or_limit_decision(self):
        metrics = json.loads(self.rows[0]["decision_metrics_json"])
        pending = metrics[-1]["secondary"]
        self.assertEqual(pending["status"], "pending")
        pending["value"] = 0
        pending["meets_limit"] = True
        self.rows[0]["decision_metrics_json"] = json.dumps(metrics)
        with self.assertRaisesRegex(OutputValidationError, "pending"):
            self.validate_rows(self.rows)
        pending["value"] = None
        self.rows[0]["decision_metrics_json"] = json.dumps(metrics)
        with self.assertRaisesRegex(OutputValidationError, "cannot establish"):
            self.validate_rows(self.rows)


if __name__ == "__main__":
    unittest.main()
