import unittest
from decimal import Decimal
from pathlib import Path

from data_access.brief_loader import load_campaign_brief
from data_access.request_loader import load_marketing_requests


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


class BriefLoaderTests(unittest.TestCase):
    def test_extracts_campaign_brief_fields(self):
        brief = load_campaign_brief("campaign_18")

        self.assertEqual(brief.campaign_id, "campaign_18")
        self.assertEqual(brief.title, "Amazon · Win the first Amazon Grocery basket")
        self.assertEqual(brief.goal, "Cost per fulfilled first grocery order.")
        self.assertIn("Atlanta and Chicago", brief.audience)
        self.assertEqual(
            brief.qualifying_outcome,
            "One paid, fulfilled first grocery order per eligible customer.",
        )
        self.assertEqual(brief.budget_usd, Decimal("640"))
        self.assertIn("Within four days", brief.decision_deadline)

    def test_resolves_all_campaign_ids_used_by_requests(self):
        requests = load_marketing_requests(
            REPOSITORY_ROOT / "dataset" / "marketing_requests.csv"
        )
        campaign_ids = {request.campaign_id for request in requests}

        self.assertEqual(len(campaign_ids), 30)
        for campaign_id in campaign_ids:
            with self.subTest(campaign_id=campaign_id):
                brief = load_campaign_brief(campaign_id)
                self.assertEqual(brief.campaign_id, campaign_id)
                self.assertTrue(brief.audience)

    def test_reports_unknown_campaign_id(self):
        with self.assertRaisesRegex(ValueError, "no campaign brief found"):
            load_campaign_brief("campaign_unknown")


if __name__ == "__main__":
    unittest.main()
