import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

from agent.tools import CaseEvidenceTools, load_case_evidence
from data_access.ab_test_accessor import load_comparison_arms
from data_access.ad_limits_accessor import load_ad_limits
from data_access.delivery_accessor import load_deliveries
from data_access.outcome_accessor import load_outcome_reports
from data_access.request_loader import load_marketing_requests
from data_access.secondary_accessor import load_secondary_reports
from data_access.video_segment_accessor import load_video_segments


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class CaseEvidenceToolsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        requests = load_marketing_requests(DATASET / "sample_marketing_requests.csv")
        cls.request = next(request for request in requests if request.case_id == "case_01")

    def test_loads_case_scoped_evidence_and_preserves_pending_records(self):
        evidence = load_case_evidence(self.request)

        self.assertEqual(evidence.brief.campaign_id, self.request.campaign_id)
        self.assertTrue(all(scope.case_id == self.request.case_id for scope in evidence.scopes))
        self.assertEqual(
            {delivery.delivery_id for delivery in evidence.deliveries},
            {"delivery_01", "delivery_02", "delivery_03", "delivery_04"},
        )
        self.assertEqual(
            {(arm.comparison_id, arm.arm_id) for arm in evidence.comparisons},
            {("ab-test_01", "arm_01"), ("ab-test_01", "arm_02")},
        )
        pending = next(
            report for report in evidence.secondary_reports
            if report.report_id == "secondary-report_04"
        )
        self.assertEqual(pending.status, "pending")
        self.assertIsNone(pending.numerator)
        self.assertTrue(evidence.video_segments)

    def test_excludes_future_evidence_and_does_not_allow_it_to_be_cited(self):
        earlier = replace(self.request, as_of=date(2026, 6, 2))
        evidence = load_case_evidence(earlier)
        tools = CaseEvidenceTools(evidence)

        self.assertFalse(evidence.comparisons)
        self.assertNotIn("outcome-report_08", {report.report_id for report in evidence.outcomes})
        with self.assertRaisesRegex(ValueError, "not retrieved"):
            tools.cite("outcome-report_08", "Supports a later result")
        with self.assertRaisesRegex(ValueError, "not retrieved"):
            tools.cite("ab-test_01", "Supports a later comparison")

    def test_batch_rows_match_existing_accessors(self):
        evidence = load_case_evidence(self.request)
        delivery = next(item for item in evidence.deliveries if item.delivery_id == "delivery_01")
        self.assertIn(
            delivery,
            load_deliveries(delivery.scope_id, delivery.ad_id, self.request.as_of),
        )
        self.assertEqual(
            [report for report in evidence.outcomes if report.delivery_id == delivery.delivery_id],
            load_outcome_reports(delivery.delivery_id, self.request.as_of),
        )
        self.assertEqual(
            [report for report in evidence.secondary_reports if report.delivery_id == delivery.delivery_id],
            load_secondary_reports(delivery.delivery_id, self.request.as_of),
        )
        self.assertEqual(
            [report for report in evidence.video_segments if report.delivery_id == delivery.delivery_id],
            load_video_segments(delivery.delivery_id, self.request.as_of),
        )
        self.assertEqual(
            list(evidence.comparisons),
            load_comparison_arms("ab-test_01", self.request.as_of),
        )
        limit = evidence.limits[0]
        self.assertIn(
            limit, load_ad_limits(limit.scope_id, limit.ad_id, self.request.as_of)
        )

    def test_ledger_requires_a_retrieved_source_and_keeps_claim_details(self):
        tools = CaseEvidenceTools(load_case_evidence(self.request))
        tools.cite("outcome-report_02", "12 confirmed outcomes")
        tools.cite("outcome-report_02", "12 confirmed outcomes")
        tools.cite("ab-test_01", "Recorded comparison")

        self.assertEqual(
            tools.evidence_refs(),
            [
                {"source_id": "outcome-report_02", "detail": "12 confirmed outcomes"},
                {"source_id": "ab-test_01", "detail": "Recorded comparison"},
            ],
        )
        with self.assertRaisesRegex(ValueError, "not retrieved"):
            tools.cite("not-a-source", "Unsupported claim")
        with self.assertRaisesRegex(ValueError, "detail"):
            tools.cite("outcome-report_02", " ")


if __name__ == "__main__":
    unittest.main()
