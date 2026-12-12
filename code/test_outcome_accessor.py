import unittest
from datetime import date

from data_access.outcome_accessor import load_outcome_reports


class OutcomeAccessorTests(unittest.TestCase):
    def test_loads_funnel_and_outcome_stages_by_delivery(self):
        reports = load_outcome_reports("delivery_01", date(2026, 5, 29))

        self.assertEqual(len(reports), 2)
        self.assertEqual({report.stage for report in reports}, {"funnel", "outcome"})
        self.assertEqual(
            {report.event: report.count for report in reports},
            {
                "attributed_new_install": 25,
                "first_fulfilled_attributed_app_order": 12,
            },
        )
        self.assertTrue(all(report.status == "confirmed" for report in reports))

    def test_keeps_pending_outcome_available_but_unconfirmed(self):
        reports = load_outcome_reports("delivery_861", date(2026, 6, 3))

        self.assertEqual({report.stage for report in reports}, {"funnel", "outcome"})
        report = next(report for report in reports if report.stage == "outcome")
        self.assertIsNone(report.count)
        self.assertEqual(report.settles_on, date(2026, 6, 5))
        self.assertEqual(report.status, "pending")

    def test_excludes_reports_not_published_by_cutoff(self):
        self.assertEqual(
            load_outcome_reports("delivery_01", date(2026, 5, 28)),
            [],
        )

    def test_returns_empty_list_for_unknown_delivery(self):
        self.assertEqual(
            load_outcome_reports("delivery_unknown", date(2026, 5, 29)),
            [],
        )


if __name__ == "__main__":
    unittest.main()
