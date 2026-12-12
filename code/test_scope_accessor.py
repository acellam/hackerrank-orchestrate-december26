import unittest
from decimal import Decimal

from data_access.scope_accessor import load_scopes_for_case


class ScopeAccessorTests(unittest.TestCase):
    def test_loads_dimensions_eligibility_and_caps_for_case(self):
        scopes = load_scopes_for_case("case_01")

        self.assertEqual([scope.scope_id for scope in scopes], ["scope_110", "scope_29"])
        self.assertTrue(all(scope.case_id == "case_01" for scope in scopes))
        self.assertTrue(all(scope.eligible for scope in scopes))
        self.assertEqual(
            [scope.max_spend_usd for scope in scopes],
            [Decimal("70.0"), Decimal("110.0")],
        )
        self.assertEqual(scopes[0].region, "Boston")
        self.assertEqual(scopes[0].channel, "facebook_feed")
        self.assertIsNone(scopes[0].language)

    def test_preserves_ineligible_scopes_and_missing_caps(self):
        scopes = load_scopes_for_case("case_02")
        ineligible = next(scope for scope in scopes if not scope.eligible)

        self.assertEqual(ineligible.region, "Chicago")
        self.assertIsNone(ineligible.max_spend_usd)

    def test_reports_unknown_case_id(self):
        with self.assertRaisesRegex(LookupError, "no scopes found"):
            load_scopes_for_case("case_unknown")


if __name__ == "__main__":
    unittest.main()
