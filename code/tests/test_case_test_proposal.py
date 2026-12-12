import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from agent.comparisons import ProposedTest, propose_case_test
from agent.tools import CaseEvidenceTools, load_case_evidence
from data_access.request_loader import load_marketing_requests
from evidence.ledger import EvidenceReference


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class CaseTestProposalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        requests = load_marketing_requests(DATASET / "sample_marketing_requests.csv")
        cls.request = next(request for request in requests if request.case_id == "case_01")
        cls.evidence = load_case_evidence(cls.request)

    def setUp(self):
        self.tools = CaseEvidenceTools(self.evidence)
        self.test = ProposedTest(
            arms=("current opening", "order-ahead shot first"),
            varied=("opening scene",),
            held_fixed=("audience", "offer", "placement"),
            decision_rule="Switch if cost per fulfilled order improves without exceeding the uninstall limit.",
            sources=(
                EvidenceReference("ab-test_01", "supports comparing creative versions"),
                EvidenceReference("delivery_03", "supports the placement under consideration"),
            ),
            arm_costs_usd=(Decimal("20"), Decimal("20")),
            setup_fee_usd=Decimal("5"),
            result_use_by=date(2026, 6, 10),
            test_start=date(2026, 6, 5),
            delivery_days=2,
            reporting_days=3,
        )

    def test_links_sources_and_uses_request_budget_for_test_feasibility(self):
        result = propose_case_test(self.tools, self.test, [Decimal("135")])
        self.assertEqual(result["available_for_test_usd"], Decimal("45"))
        self.assertEqual(result["estimated_cost_usd"], Decimal("45"))
        self.assertTrue(result["fits_budget"])
        self.assertTrue(result["fits_deadline"])
        self.assertEqual(
            [ref["source_id"] for ref in self.tools.evidence_refs()],
            ["ab-test_01", "delivery_03"],
        )

    def test_rejects_unsupported_source_without_partially_recording_claims(self):
        invalid = replace(
            self.test,
            sources=(self.test.sources[0], EvidenceReference("not-retrieved", "claim")),
        )
        with self.assertRaisesRegex(ValueError, "not retrieved"):
            propose_case_test(self.tools, invalid, [])
        self.assertEqual(self.tools.evidence_refs(), [])
        with self.assertRaisesRegex(ValueError, "supporting evidence"):
            propose_case_test(self.tools, replace(self.test, sources=()), [])

    def test_invalid_budget_or_test_does_not_record_evidence(self):
        with self.assertRaisesRegex(ValueError, "exceed budget"):
            propose_case_test(self.tools, self.test, [Decimal("181")])
        with self.assertRaisesRegex(ValueError, "distinct"):
            propose_case_test(self.tools, replace(self.test, arms=("same", "same")), [])
        self.assertEqual(self.tools.evidence_refs(), [])


if __name__ == "__main__":
    unittest.main()
