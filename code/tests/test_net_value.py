import unittest
from decimal import Decimal

from metrics.net_value import calculate_net_value, project_reservation_value


class NetValueTests(unittest.TestCase):
    def test_subtracts_explicit_incentive_and_spend(self):
        result = calculate_net_value(
            20, Decimal("9.20"), Decimal("0.55"), Decimal("135")
        )
        self.assertEqual(result.contribution_usd, Decimal("173.00"))
        self.assertEqual(result.net_value_usd, Decimal("38.00"))

    def test_supports_signed_contribution_without_deducting_returns_again(self):
        result = calculate_net_value(
            4, Decimal("-2.5"), Decimal("0"), Decimal("10")
        )
        self.assertEqual(result.net_value_usd, Decimal("-20.0"))

    def test_rejects_missing_invalid_or_negative_inputs(self):
        with self.assertRaisesRegex(ValueError, "confirmed_outcomes"):
            calculate_net_value(-1, Decimal("1"), Decimal("0"), Decimal("0"))
        with self.assertRaisesRegex(ValueError, "finite Decimal"):
            calculate_net_value(1, Decimal("NaN"), Decimal("0"), Decimal("0"))
        with self.assertRaisesRegex(ValueError, "finite Decimal"):
            calculate_net_value(1, Decimal("1"), None, Decimal("0"))
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            calculate_net_value(1, Decimal("1"), Decimal("-1"), Decimal("0"))

    def test_projects_whole_outcomes_and_subtracts_incentive_and_reservation(self):
        result = project_reservation_value(
            7, Decimal("80"), Decimal("135"), Decimal("9.20"), Decimal("0.55")
        )
        self.assertEqual(result.projected_outcomes, 11)
        self.assertEqual(result.value.contribution_usd, Decimal("95.15"))
        self.assertEqual(result.value.net_value_usd, Decimal("-39.85"))

    def test_projection_floors_exactly_at_decimal_precision_boundaries(self):
        result = project_reservation_value(
            1,
            Decimal("1"),
            Decimal("0.99999999999999999999999999999"),
            Decimal("1"),
            Decimal("0"),
        )
        self.assertEqual(result.projected_outcomes, 0)

    def test_projection_rejects_unknown_or_invalid_history(self):
        for count, spend, price in (
            (None, Decimal("1"), Decimal("1")),
            (True, Decimal("1"), Decimal("1")),
            (1, Decimal("0"), Decimal("1")),
            (1, Decimal("NaN"), Decimal("1")),
            (1, Decimal("1"), Decimal("-1")),
        ):
            with self.subTest(count=count, spend=spend, price=price):
                with self.assertRaises(ValueError):
                    project_reservation_value(
                        count, spend, price, Decimal("1"), Decimal("0")
                    )


if __name__ == "__main__":
    unittest.main()
