import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from agent.allocation_checks import ProposedAllocation, check_supported_allocations
from agent.tools import CaseEvidenceTools, load_case_evidence
from data_access.request_loader import load_marketing_requests


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class AllocationChecksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        requests = load_marketing_requests(DATASET / "sample_marketing_requests.csv")
        request = next(item for item in requests if item.case_id == "case_01")
        cls.evidence = load_case_evidence(request)

    def setUp(self):
        self.tools = CaseEvidenceTools(self.evidence)

    def test_checks_example_allocation_and_reconciles_budget(self):
        proposed = [
            ProposedAllocation("ad_12", "scope_110", Decimal("55"), 12),
            ProposedAllocation("ad_13", "scope_29", Decimal("110")),
        ]
        result = check_supported_allocations(self.tools, proposed)

        self.assertEqual(result.unallocated_budget_usd, Decimal("15"))
        self.assertEqual(result.allocations, tuple(proposed))
        cited = {item["source_id"] for item in self.tools.evidence_refs()}
        self.assertTrue({"ad-limit_01", "secondary-report_02", "secondary-report_03"} <= cited)

    def test_rejects_exceeded_caps_and_requires_capacity_projection(self):
        for allocation, error in (
            (ProposedAllocation("ad_12", "scope_110", Decimal("56"), 12), "ad spend limit"),
            (ProposedAllocation("ad_12", "scope_110", Decimal("55")), "capacity units"),
            (ProposedAllocation("ad_12", "scope_110", Decimal("55"), 13), "capacity exceeds"),
        ):
            with self.subTest(error=error):
                with self.assertRaisesRegex(ValueError, error):
                    check_supported_allocations(self.tools, [allocation])
        self.assertEqual(self.tools.evidence_refs(), [])
        with self.assertRaisesRegex(ValueError, "scope spend limit"):
            check_supported_allocations(self.tools, [
                ProposedAllocation("ad_12", "scope_110", Decimal("55"), 12),
                ProposedAllocation("ad_13", "scope_110", Decimal("16")),
            ])

    def test_rejects_pending_failing_or_ineligible_placements(self):
        for allocation, error in (
            (ProposedAllocation("ad_13", "scope_110", Decimal("1")), "passing secondary"),
            (ProposedAllocation("ad_12", "scope_29", Decimal("1")), "passing secondary"),
            (ProposedAllocation("ad_13", "unknown", Decimal("1")), "not eligible"),
        ):
            with self.subTest(error=error):
                with self.assertRaisesRegex(ValueError, error):
                    check_supported_allocations(self.tools, [allocation])
        self.assertEqual(self.tools.evidence_refs(), [])

    def test_excludes_future_limit_and_rejects_closed_current_capacity(self):
        old_limit = self.evidence.limits[0]
        future = replace(
            old_limit, limit_id="future", max_spend_usd=Decimal("0"),
            remaining_capacity=0, effective_on=date(2026, 6, 6),
            reported_on=date(2026, 6, 6),
        )
        evidence = replace(self.evidence, limits=self.evidence.limits + (future,))
        tools = CaseEvidenceTools(evidence)
        checked = check_supported_allocations(
            tools, [ProposedAllocation("ad_12", "scope_110", Decimal("55"), 12)]
        )
        self.assertEqual(checked.unallocated_budget_usd, Decimal("125"))
        current = replace(
            future, limit_id="current", effective_on=date(2026, 6, 5),
            reported_on=date(2026, 6, 5), max_spend_usd=Decimal("55"),
        )
        evidence = replace(self.evidence, limits=(old_limit, current))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            check_supported_allocations(
                CaseEvidenceTools(evidence),
                [ProposedAllocation("ad_12", "scope_110", Decimal("55"), 12)],
            )
        earlier = replace(
            old_limit, effective_on=date(2026, 6, 4), reported_on=date(2026, 6, 4)
        )
        evidence = replace(self.evidence, limits=(earlier, current))
        with self.assertRaisesRegex(ValueError, "no remaining capacity"):
            check_supported_allocations(
                CaseEvidenceTools(evidence),
                [ProposedAllocation("ad_12", "scope_110", Decimal("55"), 12)],
            )

    def test_preserves_budget_precision_beyond_decimal_context(self):
        request = replace(self.evidence.request, budget_usd=Decimal("1"))
        evidence = replace(self.evidence, request=request)
        with self.assertRaisesRegex(ValueError, "exceed the request budget"):
            check_supported_allocations(
                CaseEvidenceTools(evidence),
                [ProposedAllocation("ad_13", "scope_29", Decimal("1.0000000000000000000000000001"))],
            )

    def test_rejects_missing_qualifying_outcome_and_duplicate_allocations(self):
        evidence = replace(
            self.evidence,
            outcomes=tuple(
                row for row in self.evidence.outcomes
                if row.report_id != "outcome-report_06"
            ),
        )
        allocation = ProposedAllocation("ad_13", "scope_29", Decimal("1"))
        with self.assertRaisesRegex(ValueError, "complete qualifying outcome"):
            check_supported_allocations(CaseEvidenceTools(evidence), [allocation])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            check_supported_allocations(self.tools, [allocation, allocation])
        self.assertEqual(self.tools.evidence_refs(), [])

    def test_unrelated_report_conflict_does_not_block_selected_placement(self):
        unrelated = next(
            row for row in self.evidence.outcomes if row.report_id == "outcome-report_02"
        )
        evidence = replace(
            self.evidence,
            outcomes=self.evidence.outcomes + (replace(unrelated, report_id="duplicate"),),
        )
        result = check_supported_allocations(
            CaseEvidenceTools(evidence),
            [ProposedAllocation("ad_13", "scope_29", Decimal("1"))],
        )
        self.assertEqual(result.unallocated_budget_usd, Decimal("179"))


if __name__ == "__main__":
    unittest.main()
