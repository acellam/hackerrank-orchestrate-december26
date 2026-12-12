import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from agent.processor import process_request
from agent.full_run import load_output_cache, run_full_requests
from data_access.request_loader import load_marketing_requests
from output.validation import validate_output_csv
from output.writer import OutputRecord


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class FullRunTests(unittest.TestCase):
    def setUp(self):
        self.requests = load_marketing_requests(
            DATASET / "sample_marketing_requests.csv"
        )[:3]

    def record(self, request):
        return OutputRecord(
            case_id=request.case_id,
            allocations=[
                {
                    "ad_variant_id": "ad_variant",
                    "scope": {"scope_id": "scope"},
                    "allocation_usd": request.budget_usd,
                }
            ],
            unallocated_budget_usd=Decimal("0"),
            decision_metrics=[],
            creative_recommendations=[],
            comparisons=[],
            evidence_refs=[],
            rationale="No supported placement was identified.",
        )

    def test_runs_batches_and_writes_valid_output(self):
        calls = []

        def processor(request):
            calls.append(request.case_id)
            return self.record(request)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output.csv"
            cache = Path(directory) / "run.jsonl"
            records = run_full_requests(
                self.requests,
                processor,
                output,
                cache,
                batch_size=2,
            )
            self.assertEqual(len(records), 3)
            self.assertEqual(calls, [request.case_id for request in self.requests])
            validate_output_csv(output, self.requests)
            cached = load_output_cache(cache, self.requests)
            self.assertEqual(set(cached), {request.case_id for request in self.requests})

    def test_resume_skips_cached_cases_and_preserves_cache_on_failure(self):
        first = self.record(self.requests[0])
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "run.jsonl"
            output = Path(directory) / "output.csv"
            from agent.full_run import append_output_cache

            append_output_cache(cache, first)
            calls = []

            def processor(request):
                calls.append(request.case_id)
                if request.case_id == self.requests[2].case_id:
                    raise RuntimeError("provider unavailable")
                return self.record(request)

            with self.assertRaisesRegex(RuntimeError, "provider unavailable"):
                run_full_requests(
                    self.requests,
                    processor,
                    output,
                    cache,
                    batch_size=2,
                )
            self.assertNotIn(self.requests[0].case_id, calls)
            cached = load_output_cache(cache, self.requests)
            self.assertEqual(
                set(cached),
                {self.requests[0].case_id, self.requests[1].case_id},
            )
            self.assertFalse(output.exists())

    def test_processor_returns_a_contract_record_for_a_real_sample(self):
        record = process_request(self.requests[0])
        self.assertEqual(record.case_id, self.requests[0].case_id)
        self.assertIsInstance(record.allocations, list)
        self.assertTrue(record.rationale)

    def test_rejects_wrong_case_and_invalid_batch_size(self):
        wrong = self.record(self.requests[0])
        wrong = OutputRecord(
            **{
                **wrong.__dict__,
                "case_id": self.requests[1].case_id,
            }
        )
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "returned case_id"):
                run_full_requests(
                    self.requests,
                    lambda request: wrong,
                    Path(directory) / "output.csv",
                    Path(directory) / "run.jsonl",
                )
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "positive integer"):
                run_full_requests(
                    self.requests,
                    lambda request: self.record(request),
                    Path(directory) / "output.csv",
                    Path(directory) / "run.jsonl",
                    batch_size=0,
                )


if __name__ == "__main__":
    unittest.main()
