import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

from agent.peer_evidence import assess_peer_secondary_benchmark, load_peer_evidence
from agent.tools import CaseEvidenceTools, load_case_evidence
from data_access.request_loader import load_marketing_requests


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class PeerEvidenceToolsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        requests = load_marketing_requests(DATASET / "sample_marketing_requests.csv")
        cls.request = next(request for request in requests if request.case_id == "case_33")
        cls.client = load_case_evidence(cls.request)
        cls.peer = load_peer_evidence(cls.request)

    def test_retrieves_peer_records_and_rejects_mismatched_comparison(self):
        self.assertTrue(all(ad.ad_source == "peer" for ad in self.peer.ads))
        assessment = assess_peer_secondary_benchmark(
            self.client, "delivery_519", self.peer, "delivery_734"
        )
        self.assertFalse(assessment.allowed)
        self.assertIn("goal_unavailable_or_different", assessment.reasons)
        self.assertIn("secondary_metric_unavailable_or_different", assessment.reasons)
        self.assertIn("audience", assessment.reasons)
        self.assertIn("delivery_734", assessment.source_ids)

    def test_fails_closed_when_definitions_or_secondary_metrics_are_missing(self):
        assessment = assess_peer_secondary_benchmark(
            self.client, "delivery_519", self.peer, "delivery_736"
        )
        self.assertFalse(assessment.allowed)
        self.assertIn("goal_definition_or_outcome_unavailable", assessment.reasons)
        self.assertIn("secondary_metric_unavailable_or_different", assessment.reasons)

    def test_allows_only_matching_confirmed_secondary_evidence(self):
        definition = "One paid and delivered eligible first order."
        client = replace(
            self.client,
            outcomes=tuple(
                replace(row, measurement_definition=definition)
                if row.delivery_id == "delivery_519" and row.stage == "outcome" else row
                for row in self.client.outcomes
            ),
        )
        peer = replace(
            self.peer,
            outcomes=tuple(
                replace(row, measurement_definition=definition)
                if row.delivery_id == "delivery_736" and row.stage == "outcome" else row
                for row in self.peer.outcomes
            ),
            secondary_reports=tuple(
                replace(row, metric=self.request.secondary_metric, window_days=4)
                if row.delivery_id == "delivery_736" else row
                for row in self.peer.secondary_reports
            ),
        )
        result = assess_peer_secondary_benchmark(client, "delivery_519", peer, "delivery_736")
        self.assertTrue(result.allowed)
        self.assertIn("outcome-report_1074", result.source_ids)
        changed = replace(
            peer,
            secondary_reports=tuple(
                replace(row, window_days=3) if row.delivery_id == "delivery_736" else row
                for row in peer.secondary_reports
            ),
        )
        mismatch = assess_peer_secondary_benchmark(client, "delivery_519", changed, "delivery_736")
        self.assertFalse(mismatch.allowed)
        self.assertIn("measurement_window", mismatch.reasons)
        pending = replace(
            peer,
            secondary_reports=tuple(
                replace(row, numerator=None, status="pending")
                if row.delivery_id == "delivery_736" else row
                for row in peer.secondary_reports
            ),
        )
        self.assertIn(
            "secondary_rate_unavailable",
            assess_peer_secondary_benchmark(
                client, "delivery_519", pending, "delivery_736"
            ).reasons,
        )

    def test_enforces_cutoff_and_request_identity(self):
        earlier = replace(self.request, as_of=date(2026, 11, 11))
        peer = load_peer_evidence(earlier)
        self.assertNotIn("delivery_734", {row.delivery_id for row in peer.deliveries})
        self.assertTrue(all(row.reported_on <= earlier.as_of for row in peer.outcomes))
        with self.assertRaisesRegex(ValueError, "same request"):
            assess_peer_secondary_benchmark(self.client, "delivery_519", peer, "delivery_735")

    def test_records_peer_evidence_after_case_and_cutoff_are_checked(self):
        tools = CaseEvidenceTools(self.client)
        with self.assertRaisesRegex(ValueError, "not retrieved"):
            tools.cite("delivery_734", "Different audience")
        tools.include_peer_evidence(self.peer)
        tools.cite("delivery_734", "Different audience")
        self.assertEqual(tools.evidence_refs()[0]["source_id"], "delivery_734")
        earlier = replace(self.request, as_of=date(2026, 11, 11))
        with self.assertRaisesRegex(ValueError, "same request"):
            tools.include_peer_evidence(load_peer_evidence(earlier))


if __name__ == "__main__":
    unittest.main()
