import unittest
from decimal import Decimal

from metrics.net_value import calculate_net_value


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


if __name__ == "__main__":
    unittest.main()
