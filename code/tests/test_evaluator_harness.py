import csv
import json
import tempfile
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path

from data_access.request_loader import load_marketing_requests
from evaluation.main import check_evidence_references, evaluate_output
from evaluation.usage import UsageTracker, write_usage_report
from package_submission import package_submission
from output.writer import OutputRecord, write_output_csv


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class EvaluatorHarnessTests(unittest.TestCase):
    def setUp(self):
        self.requests = load_marketing_requests(
            DATASET / "sample_marketing_requests.csv"
        )[:2]

    def test_evaluator_writes_one_verdict_and_checks_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "output.csv"
            records = [
                OutputRecord(
                    case_id=request.case_id,
                    allocations=[],
                    unallocated_budget_usd=request.budget_usd,
                    decision_metrics=[],
                    creative_recommendations=[],
                    comparisons=[],
                    evidence_refs=[
                        {"source_id": request.case_id, "detail": "Client budget"}
                    ],
                    rationale="No supported allocation was identified.",
                )
                for request in self.requests
            ]
            write_output_csv(records, self.requests, output)

            verdicts = evaluate_output(self.requests, output)
            self.assertEqual(len(verdicts), 2)
            self.assertEqual({item.case_id for item in verdicts}, {
                request.case_id for request in self.requests
            })
            self.assertTrue(all(item.verdict == "pass" for item in verdicts))

    def test_evidence_references_must_exist_for_case_cutoff(self):
        request = self.requests[0]
        known = check_evidence_references(
            request, [{"source_id": request.case_id, "detail": "Case budget"}]
        )
        self.assertEqual(known, [])
        unknown = check_evidence_references(
            request, [{"source_id": "not-a-retrieved-record", "detail": "Unknown"}]
        )
        self.assertEqual(unknown, ["not-a-retrieved-record"])

    def test_usage_report_records_totals_and_per_request_averages(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "usage_report.md"
            tracker = UsageTracker()
            tracker.record("provider", "model-a", 100, 25)
            tracker.record("provider", "model-a", 50, 25)
            write_usage_report(
                tracker,
                2,
                report,
                {"model-a": Decimal("0.02")},
            )
            text = report.read_text(encoding="utf-8")
            self.assertIn("- Model calls: 2", text)
            self.assertIn("- Total tokens: 200", text)
            self.assertIn("- Average tokens/request: 100.00", text)

    def test_submission_package_contains_readme_entrypoint_and_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "code.zip"
            package_submission(destination)
            with zipfile.ZipFile(destination) as archive:
                names = set(archive.namelist())
            self.assertIn("code/main.py", names)
            self.assertIn("code/evaluation/evaluation.md", names)
            self.assertIn("code/evaluation/usage_report.md", names)
            self.assertIn("README.md", names)
            self.assertFalse(any("scored_agent_traces" in name for name in names))


if __name__ == "__main__":
    unittest.main()
