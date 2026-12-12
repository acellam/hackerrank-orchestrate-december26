import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from data_access.video_segment_accessor import load_video_segments


class VideoSegmentAccessorTests(unittest.TestCase):
    def test_loads_segment_windows_retention_and_cta_clicks(self):
        segments = load_video_segments("delivery_03", date(2026, 5, 28))

        self.assertEqual(len(segments), 4)
        first = segments[0]
        self.assertEqual((first.segment_start_ms, first.segment_end_ms), (0, 3000))
        self.assertEqual(first.playbacks_at_start, 1180)
        self.assertEqual(first.playbacks_at_end, 690)
        self.assertEqual(first.retention_rate, Decimal(690) / Decimal(1180))
        self.assertEqual(first.cta_clicks, 14)

    def test_excludes_segments_reported_after_cutoff(self):
        self.assertEqual(
            load_video_segments("delivery_03", date(2026, 5, 27)),
            [],
        )

    def test_zero_playbacks_has_no_retention_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "segments.sqlite"
            connection = sqlite3.connect(str(database_path))
            connection.execute(
                """
                CREATE TABLE video_segment_metrics (
                    segment_report_id TEXT,
                    delivery_id TEXT,
                    segment_start_ms INTEGER,
                    segment_end_ms INTEGER,
                    playbacks_at_start INTEGER,
                    playbacks_at_end INTEGER,
                    cta_clicks INTEGER,
                    reported_on TEXT
                )
                """
            )
            connection.execute(
                "INSERT INTO video_segment_metrics VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("segment-zero", "delivery-zero", 0, 1000, 0, 0, None, "2026-05-28"),
            )
            connection.commit()
            connection.close()

            segments = load_video_segments(
                "delivery-zero", date(2026, 5, 28), database_path
            )

        self.assertIsNone(segments[0].retention_rate)
        self.assertIsNone(segments[0].cta_clicks)


if __name__ == "__main__":
    unittest.main()
