import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal

from data_access.ad_catalog_accessor import load_ads_for_campaign
from data_access.delivery_accessor import load_deliveries
from data_access.video_segment_accessor import load_video_segments
from metrics.video import analyze_video_segments


class VideoAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.cutoff = date(2026, 5, 28)
        self.delivery = load_deliveries("scope_29", "ad_13", self.cutoff)[0]
        self.ad = next(
            ad for ad in load_ads_for_campaign("campaign_03") if ad.ad_id == "ad_13"
        )
        self.segments = load_video_segments("delivery_03", self.cutoff)

    def test_reports_original_video_timestamps_and_observed_metrics(self):
        segments = analyze_video_segments(
            self.delivery, self.ad, self.segments, self.cutoff
        )
        first = segments[0]
        self.assertEqual(len(segments), 4)
        self.assertEqual(first.segment_report_id, "video-segment_01")
        self.assertEqual((first.start_ms, first.end_ms), (0, 3000))
        self.assertEqual(first.drop_off_count, 490)
        self.assertEqual(first.retention_rate, Decimal(690) / Decimal(1180))
        self.assertEqual(first.cta_clicks, 14)
        self.assertEqual(
            first.original_video.name, "scheduled-pickup-1094349916323568.mp4"
        )

    def test_excludes_future_segments_and_keeps_zero_playbacks_undefined(self):
        first = self.segments[0]
        future = replace(first, reported_on=date(2026, 5, 29))
        empty = replace(
            first, playbacks_at_start=0, playbacks_at_end=0, cta_clicks=None
        )
        result = analyze_video_segments(
            self.delivery, self.ad, [future, empty], self.cutoff
        )
        self.assertEqual(len(result), 1)
        self.assertIsNone(result[0].retention_rate)
        self.assertIsNone(result[0].cta_clicks)

    def test_rejects_mismatched_or_invalid_evidence(self):
        with self.assertRaisesRegex(ValueError, "delivery and ad"):
            analyze_video_segments(
                self.delivery, replace(self.ad, ad_id="other"),
                self.segments, self.cutoff,
            )
        with self.assertRaisesRegex(ValueError, "segment and delivery"):
            analyze_video_segments(
                self.delivery, self.ad,
                [replace(self.segments[0], delivery_id="other")], self.cutoff,
            )
        with self.assertRaisesRegex(ValueError, "invalid video segment"):
            analyze_video_segments(
                self.delivery, self.ad,
                [replace(self.segments[0], playbacks_at_end=9999)], self.cutoff,
            )


if __name__ == "__main__":
    unittest.main()
