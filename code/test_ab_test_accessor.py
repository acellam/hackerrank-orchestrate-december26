import unittest
from datetime import date

from data_access.ab_test_accessor import load_comparison_arms


class ABTestAccessorTests(unittest.TestCase):
    def test_loads_arms_and_design_fields_by_cutoff(self):
        rows = load_comparison_arms("ab-test_01", date(2026, 6, 3))

        self.assertEqual(len(rows), 2)
        self.assertEqual({row.arm_id for row in rows}, {"arm_01", "arm_02"})
        self.assertEqual(
            {row.delivery_id for row in rows}, {"delivery_01", "delivery_02"}
        )
        self.assertTrue(all(row.changed_element for row in rows))
        self.assertTrue(all(row.held_fixed for row in rows))

    def test_preserves_multiple_deliveries_in_one_arm(self):
        rows = load_comparison_arms("ab-test_107", date(2026, 3, 27))
        treatment_deliveries = [
            row.delivery_id for row in rows if row.arm_id == "arm_02"
        ]

        self.assertEqual(
            treatment_deliveries, ["delivery_574", "delivery_575"]
        )
        self.assertEqual(len(rows), 3)

    def test_excludes_comparisons_not_reported_by_cutoff(self):
        self.assertEqual(
            load_comparison_arms("ab-test_01", date(2026, 6, 2)),
            [],
        )

    def test_returns_empty_list_for_unknown_comparison(self):
        self.assertEqual(
            load_comparison_arms("ab-test_unknown", date(2026, 6, 3)),
            [],
        )


if __name__ == "__main__":
    unittest.main()
