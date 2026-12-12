import unittest
from datetime import date

from data_access.secondary_accessor import load_secondary_reports


class SecondaryAccessorTests(unittest.TestCase):
    def test_loads_numerator_denominator_and_window(self):
        reports = load_secondary_reports("delivery_01", date(2026, 6, 3))

        self.assertEqual(len(reports), 1)
        report = reports[0]
        self.assertEqual(report.metric, "seven_day_uninstall_rate")
        self.assertEqual(report.numerator, 3)
        self.assertEqual(report.denominator, 25)
        self.assertEqual(report.window_days, 7)
        self.assertEqual(report.status, "confirmed")

    def test_keeps_unsettled_metric_as_pending(self):
        reports = load_secondary_reports("delivery_04", date(2026, 6, 6))

        self.assertEqual(len(reports), 1)
        report = reports[0]
        self.assertIsNone(report.numerator)
        self.assertEqual(report.denominator, 28)
        self.assertEqual(report.settles_on, date(2026, 6, 8))
        self.assertEqual(report.status, "pending")

    def test_excludes_reports_not_published_by_cutoff(self):
        self.assertEqual(
            load_secondary_reports("delivery_04", date(2026, 6, 4)),
            [],
        )

    def test_returns_empty_list_for_unknown_delivery(self):
        self.assertEqual(
            load_secondary_reports("delivery_unknown", date(2026, 6, 6)),
            [],
        )


if __name__ == "__main__":
    unittest.main()
