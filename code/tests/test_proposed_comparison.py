import unittest
from datetime import date
from decimal import Decimal

from planning.comparisons import propose_comparison


class ProposedComparisonTests(unittest.TestCase):
    def test_includes_arm_costs_fee_and_reporting_time(self):
        result = propose_comparison(
            ("current", "size cue"), ["opening"], ["audience", "placement"],
            "Switch if cost improves and returns remain within limit.",
            Decimal("184"), [Decimal("124")], date(2026, 9, 23),
            arm_costs_usd=(Decimal("27"), Decimal("27")),
            setup_fee_usd=Decimal("6"),
            test_start=date(2026, 9, 23),
            delivery_days=2,
            reporting_days=7,
            result_use_by=date(2026, 10, 1),
        )
        self.assertEqual(result["estimated_cost_usd"], Decimal("60"))
        self.assertEqual(result["available_for_test_usd"], Decimal("60"))
        self.assertEqual(result["estimated_arm_costs_usd"], [Decimal("27"), Decimal("27")])
        self.assertEqual(result["setup_fee_usd"], Decimal("6"))
        self.assertEqual(result["estimated_result_date"], "2026-10-02")
        self.assertTrue(result["fits_budget"])
        self.assertFalse(result["fits_deadline"])

    def test_unknown_cost_or_timing_does_not_claim_feasibility(self):
        result = propose_comparison(
            ("current", "new"), ["opening"], ["audience"],
            "Switch if primary improves without breaching the secondary limit.",
            Decimal("50"), [], date(2026, 9, 23),
            arm_costs_usd=(Decimal("20"), Decimal("20")),
            result_use_by=date(2026, 10, 1),
        )
        self.assertIsNone(result["estimated_cost_usd"])
        self.assertIsNone(result["fits_budget"])
        self.assertIsNone(result["fits_deadline"])

    def test_omits_unspecified_cost_and_deadline_and_rejects_bad_inputs(self):
        result = propose_comparison(
            ("current", "new"), ["opening"], ["audience"],
            "Switch only if both metrics meet the rule.", Decimal("0"), [],
            date(2026, 9, 23),
        )
        self.assertNotIn("fits_budget", result)
        self.assertNotIn("fits_deadline", result)
        with self.assertRaisesRegex(ValueError, "distinct"):
            propose_comparison(
                ("same", "same"), ["opening"], ["audience"], "rule",
                Decimal("0"), [], date(2026, 9, 23),
            )
        with self.assertRaisesRegex(ValueError, "reporting_days"):
            propose_comparison(
                ("current", "new"), ["opening"], ["audience"], "rule",
                Decimal("0"), [], date(2026, 9, 23), reporting_days=-1,
            )

    def test_budget_and_estimate_preserve_precision(self):
        result = propose_comparison(
            ("current", "new"), ["opening"], ["audience"], "rule",
            Decimal("60"), [], date(2026, 9, 23),
            arm_costs_usd=(Decimal("30.0000000000000000000000000001"), Decimal("30")),
            setup_fee_usd=Decimal("0"),
        )
        self.assertEqual(
            result["estimated_cost_usd"], Decimal("60.0000000000000000000000000001")
        )
        self.assertFalse(result["fits_budget"])
        with self.assertRaisesRegex(ValueError, "exceed budget"):
            propose_comparison(
                ("current", "new"), ["opening"], ["audience"], "rule",
                Decimal("10"), [Decimal("10.0000000000000000000000000001")],
                date(2026, 9, 23),
            )

    def test_rejects_retroactive_test_and_recognizes_passed_deadline(self):
        args = (
            ("current", "new"), ["opening"], ["audience"], "rule",
            Decimal("10"), [], date(2026, 9, 23),
        )
        with self.assertRaisesRegex(ValueError, "must not precede"):
            propose_comparison(*args, test_start=date(2026, 9, 22))
        result = propose_comparison(*args, result_use_by=date(2026, 9, 22))
        self.assertFalse(result["fits_deadline"])


if __name__ == "__main__":
    unittest.main()
