import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from agent.completed_comparisons import analyze_comparison_metrics
from agent.tools import CaseEvidenceTools, load_case_evidence
from data_access.request_loader import load_marketing_requests
from metrics.funnel import compute_funnel_metrics, compute_funnel_metrics_from_records


DATASET = Path(__file__).resolve().parents[2] / "dataset"


class CompletedComparisonMetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        samples = load_marketing_requests(DATASET / "sample_marketing_requests.csv")
        scored = load_marketing_requests(DATASET / "marketing_requests.csv")
        cls.sample = next(item for item in samples if item.case_id == "case_01")
        cls.multi = next(item for item in scored if item.case_id == "case_107")
        cls.sample_evidence = load_case_evidence(cls.sample)

    def test_computes_both_arms_and_cites_the_actual_records(self):
        tools = CaseEvidenceTools(self.sample_evidence)
        result = analyze_comparison_metrics(tools, "ab-test_01")
        video, text = result.arms

        self.assertEqual((video.spend_usd, video.confirmed_outcomes), (Decimal("72"), 12))
        self.assertEqual((video.primary_value, video.secondary.value_pct), (Decimal("6"), Decimal("12")))
        self.assertFalse(video.secondary.meets_limit)
        self.assertEqual((text.primary_value, text.secondary.value_pct), (Decimal("9"), Decimal("4")))
        self.assertTrue(text.secondary.meets_limit)
        self.assertEqual(result.primary_difference, Decimal("3"))
        self.assertEqual(result.secondary_difference_pct, Decimal("-8"))
        self.assertEqual(
            {ref["source_id"] for ref in tools.evidence_refs()},
            {"ab-test_01", "delivery_01", "delivery_02", "outcome-report_02",
             "outcome-report_04", "secondary-report_01", "secondary-report_02"},
        )

    def test_pools_all_deliveries_of_the_same_arm(self):
        result = analyze_comparison_metrics(
            CaseEvidenceTools(load_case_evidence(self.multi)), "ab-test_107"
        )
        self.assertEqual(result.arms[1].delivery_ids, ("delivery_574", "delivery_575"))
        self.assertEqual(result.arms[1].confirmed_outcomes, 168)
        self.assertEqual(result.arms[1].spend_usd, Decimal("582.48"))
        self.assertEqual(
            (result.arms[1].secondary.numerator, result.arms[1].secondary.denominator),
            (80, 936),
        )

    def test_withholds_differences_for_missing_or_pending_reports(self):
        evidence = replace(
            self.sample_evidence,
            outcomes=tuple(
                row for row in self.sample_evidence.outcomes
                if row.report_id != "outcome-report_04"
            ),
            secondary_reports=tuple(
                replace(row, numerator=None, settles_on=date(2026, 6, 8), status="pending")
                if row.report_id == "secondary-report_02" else row
                for row in self.sample_evidence.secondary_reports
            ),
        )
        result = analyze_comparison_metrics(CaseEvidenceTools(evidence), "ab-test_01")
        self.assertEqual(result.arms[1].outcome_status, "unavailable")
        self.assertIsNone(result.arms[1].primary_value)
        self.assertEqual(result.arms[1].secondary.status, "pending")
        self.assertIsNone(result.primary_difference)
        self.assertIsNone(result.secondary_difference_pct)

    def test_does_not_invent_net_value_without_ad_specific_terms(self):
        request = replace(self.sample, objective="net_value")
        evidence = replace(self.sample_evidence, request=request)
        result = analyze_comparison_metrics(CaseEvidenceTools(evidence), "ab-test_01")
        self.assertTrue(all(arm.primary_status == "unavailable" for arm in result.arms))
        self.assertIsNone(result.primary_difference)

    def test_withholds_differences_for_different_definitions_or_windows(self):
        evidence = replace(
            self.sample_evidence,
            outcomes=tuple(
                replace(row, measurement_definition="Different outcome definition")
                if row.report_id == "outcome-report_04" else row
                for row in self.sample_evidence.outcomes
            ),
            secondary_reports=tuple(
                replace(row, window_days=14)
                if row.report_id == "secondary-report_02" else row
                for row in self.sample_evidence.secondary_reports
            ),
        )
        result = analyze_comparison_metrics(CaseEvidenceTools(evidence), "ab-test_01")
        self.assertIsNone(result.primary_difference)
        self.assertIsNone(result.secondary_difference_pct)

    def test_record_based_funnel_matches_existing_engine(self):
        actual = compute_funnel_metrics_from_records(
            self.sample_evidence.deliveries, self.sample_evidence.outcomes,
            self.sample.as_of, self.sample.success_event,
        )
        expected = compute_funnel_metrics(self.sample.as_of, self.sample.success_event)
        case_keys = {(item.scope_id, item.ad_id) for item in actual}
        self.assertEqual(actual, [item for item in expected if (item.scope_id, item.ad_id) in case_keys])

    def test_rejects_noncomparable_arm_pooling_without_citations(self):
        evidence = load_case_evidence(self.multi)
        evidence = replace(
            evidence,
            deliveries=tuple(
                replace(item, ad_id="other-ad") if item.delivery_id == "delivery_575" else item
                for item in evidence.deliveries
            ),
        )
        tools = CaseEvidenceTools(evidence)
        with self.assertRaisesRegex(ValueError, "different scopes or ads"):
            analyze_comparison_metrics(tools, "ab-test_107")
        self.assertEqual(tools.evidence_refs(), [])


if __name__ == "__main__":
    unittest.main()
