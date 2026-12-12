import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal

from data_access.secondary_accessor import load_secondary_reports
from metrics.secondary import evaluate_secondary_limit


class SecondaryLimitTests(unittest.TestCase):
    def test_real_reports_and_both_limit_directions(self):
        as_of = date(2026, 6, 3)
        reports = load_secondary_reports("delivery_01", as_of)
        result = evaluate_secondary_limit(
            reports, ["delivery_01"], "seven_day_uninstall_rate",
            "<=", Decimal("12"), as_of,
        )
        self.assertEqual((result.numerator, result.denominator), (3, 25))
        self.assertEqual(result.value_pct, Decimal("12"))
        self.assertEqual(result.status, "confirmed")
        self.assertTrue(result.meets_limit)
        self.assertEqual(result.report_ids, ("secondary-report_01",))
        self.assertFalse(evaluate_secondary_limit(
            reports, ["delivery_01"], "seven_day_uninstall_rate",
            ">=", Decimal("13"), as_of,
        ).meets_limit)

    def test_pending_missing_and_zero_denominator_do_not_pass(self):
        as_of = date(2026, 6, 6)
        report = load_secondary_reports("delivery_04", as_of)[0]
        result = evaluate_secondary_limit(
            [report], ["delivery_04"], report.metric, "<=", Decimal("10"), as_of
        )
        self.assertEqual(result.status, "pending")
        self.assertIsNone(result.meets_limit)
        missing = evaluate_secondary_limit(
            [report], ["delivery_04", "missing"], report.metric, "<=", Decimal("10"), as_of
        )
        self.assertEqual(missing.status, "unavailable")
        self.assertEqual(missing.missing_delivery_ids, ("missing",))
        self.assertIsNone(missing.meets_limit)
        zero = replace(report, numerator=0, denominator=0, settles_on=None)
        result = evaluate_secondary_limit(
            [zero], ["delivery_04"], report.metric, "<=", Decimal("10"), as_of
        )
        self.assertEqual(result.status, "unavailable")
        self.assertIsNone(result.value_pct)

    def test_uses_latest_available_revision_and_refuses_mixed_windows(self):
        as_of = date(2026, 6, 3)
        original = load_secondary_reports("delivery_01", as_of)[0]
        newer = replace(original, report_id="new", numerator=1, reported_on=date(2026, 6, 4))
        result = evaluate_secondary_limit(
            [original, newer], ["delivery_01"], original.metric, "<=", Decimal("10"), as_of
        )
        self.assertEqual(result.report_ids, (original.report_id,))
        result = evaluate_secondary_limit(
            [original, newer], ["delivery_01"], original.metric, "<=", Decimal("10"),
            date(2026, 6, 4),
        )
        self.assertEqual(result.value_pct, Decimal("4"))
        other = replace(original, delivery_id="other", window_days=3)
        with self.assertRaisesRegex(ValueError, "different windows"):
            evaluate_secondary_limit(
                [original, other], ["delivery_01", "other"], original.metric,
                "<=", Decimal("10"), as_of,
            )

    def test_compares_threshold_without_decimal_rounding(self):
        as_of = date(2026, 6, 3)
        original = load_secondary_reports("delivery_01", as_of)[0]
        report = replace(original, numerator=1, denominator=3)
        result = evaluate_secondary_limit(
            [report], ["delivery_01"], report.metric, "<=",
            Decimal("33.33333333333333333333333333"), as_of,
        )
        self.assertFalse(result.meets_limit)
        result = evaluate_secondary_limit(
            [report], ["delivery_01"], report.metric, ">=",
            Decimal("33.33333333333333333333333334"), as_of,
        )
        self.assertFalse(result.meets_limit)

    def test_pools_counts_not_individual_percentages(self):
        as_of = date(2026, 6, 3)
        report = load_secondary_reports("delivery_01", as_of)[0]
        other = replace(
            report, report_id="other-report", delivery_id="other",
            numerator=1, denominator=5,
        )
        result = evaluate_secondary_limit(
            [report, other], ["delivery_01", "other"], report.metric,
            "<=", Decimal("14"), as_of,
        )
        self.assertEqual((result.numerator, result.denominator), (4, 30))
        self.assertTrue(result.meets_limit)


if __name__ == "__main__":
    unittest.main()
