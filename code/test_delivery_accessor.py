import unittest
from datetime import date
from decimal import Decimal

from data_access.delivery_accessor import load_deliveries


class DeliveryAccessorTests(unittest.TestCase):
    def test_loads_delivery_metrics_for_scope_and_ad(self):
        deliveries = load_deliveries(
            "scope_110", "ad_13", date(2026, 5, 26)
        )

        self.assertEqual(len(deliveries), 1)
        delivery = deliveries[0]
        self.assertEqual(delivery.delivery_id, "delivery_01")
        self.assertEqual(delivery.delivery_date, date(2026, 5, 26))
        self.assertEqual(delivery.impressions, 6400)
        self.assertEqual(delivery.clicks, 168)
        self.assertEqual(delivery.interactions, 245)
        self.assertEqual(delivery.video_starts, 1040)
        self.assertEqual(delivery.spend_usd, Decimal("72.0"))

    def test_excludes_deliveries_after_cutoff_and_preserves_null_metrics(self):
        self.assertEqual(
            load_deliveries("scope_110", "ad_13", date(2026, 5, 25)),
            [],
        )
        delivery = load_deliveries(
            "scope_110", "ad_12", date(2026, 5, 26)
        )[0]
        self.assertIsNone(delivery.video_starts)

    def test_returns_empty_list_for_unmatched_scope_and_ad(self):
        self.assertEqual(
            load_deliveries("scope_unknown", "ad_unknown", date(2026, 5, 26)),
            [],
        )


if __name__ == "__main__":
    unittest.main()
