import csv
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from data_access.request_loader import load_marketing_requests
from output.validation import OUTPUT_FIELDS, OutputValidationError, validate_output_csv
from output.writer import OutputRecord, write_output_csv


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class OutputWriterTests(unittest.TestCase):
    def setUp(self):
        self.requests = load_marketing_requests(DATASET / "sample_marketing_requests.csv")
        with (DATASET / "sample_output.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.records = [
            OutputRecord(
                case_id=row["case_id"],
                allocations=json.loads(row["allocations_json"], parse_float=Decimal),
                unallocated_budget_usd=Decimal(row["unallocated_budget_usd"]),
                decision_metrics=json.loads(row["decision_metrics_json"], parse_float=Decimal),
                creative_recommendations=json.loads(
                    row["creative_recommendations_json"], parse_float=Decimal
                ),
                comparisons=json.loads(row["comparisons_json"], parse_float=Decimal),
                evidence_refs=json.loads(row["evidence_refs_json"], parse_float=Decimal),
                rationale=row["rationale"],
            )
            for row in rows
        ]

    def test_writes_all_sample_cases_with_exact_header_and_lf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "output.csv"
            write_output_csv(iter(self.records), iter(self.requests), path)
            validate_output_csv(path, self.requests)
            content = path.read_bytes()
            self.assertNotIn(b"\r\n", content)
            self.assertEqual(content.splitlines()[0].decode(), ",".join(OUTPUT_FIELDS))
            with path.open(encoding="utf-8", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), len(self.requests))

    def test_invalid_run_does_not_replace_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "output.csv"
            path.write_text("existing output", encoding="utf-8")
            with self.assertRaises(OutputValidationError):
                write_output_csv(self.records[:-1], self.requests, path)
            self.assertEqual(path.read_text(encoding="utf-8"), "existing output")
            self.assertEqual(list(Path(directory).iterdir()), [path])


if __name__ == "__main__":
    unittest.main()
