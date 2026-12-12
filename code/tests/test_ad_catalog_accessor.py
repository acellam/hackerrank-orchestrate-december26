import unittest

from data_access.ad_catalog_accessor import load_ads_for_campaign


class AdCatalogAccessorTests(unittest.TestCase):
    def test_loads_campaign_and_peer_ads(self):
        ads = load_ads_for_campaign("campaign_03")

        self.assertEqual(len(ads), 9)
        sources = {ad.ad_source for ad in ads}
        self.assertEqual(sources, {"campaign", "peer"})
        peer = next(ad for ad in ads if ad.ad_source == "peer")
        self.assertEqual(peer.ad_id, "ad_17")
        self.assertEqual(peer.brand, "Dunkin’")
        self.assertIsNone(peer.cta)
        self.assertTrue(peer.media_path.endswith(".jpg"))

    def test_preserves_missing_copy_and_cta(self):
        ads = load_ads_for_campaign("campaign_24")
        ad = next(ad for ad in ads if ad.ad_id == "ad_116")

        self.assertIsNone(ad.ad_copy)
        self.assertIsNone(ad.cta)
        self.assertIn(".mp4", ad.media_path)

    def test_reports_unknown_campaign_id(self):
        with self.assertRaisesRegex(LookupError, "no ads found"):
            load_ads_for_campaign("campaign_unknown")


if __name__ == "__main__":
    unittest.main()
