from contextlib import closing
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from metrics import FunnelMetrics, StageCount, compute_funnel_metrics


class FunnelMetricsTests(unittest.TestCase):
    def test_requires_a_qualifying_event(self):
        with self.assertRaisesRegex(ValueError, "qualifying_event"):
            compute_funnel_metrics(date(2026, 6, 3), " ")

    def test_computes_metrics_from_real_dataset(self):
        metrics = compute_funnel_metrics(
            date(2026, 6, 3), "first_fulfilled_attributed_app_order"
        )

        result = next(
            metric
            for metric in metrics
            if metric.scope_id == "scope_110" and metric.ad_id == "ad_13"
        )
        self.assertEqual(
            result,
            FunnelMetrics(
                scope_id="scope_110",
                ad_id="ad_13",
                delivery_count=1,
                impressions=6400,
                clicks=168,
                spend_usd=Decimal("72.0"),
                ctr=Decimal("0.02625"),
                confirmed_outcomes=12,
                outcome_status="confirmed",
                cost_per_confirmed_outcome=Decimal("6.0"),
                delivery_ids=("delivery_01",),
                outcome_report_ids=("outcome-report_01", "outcome-report_02"),
                stage_counts=(
                    StageCount(
                        stage="funnel",
                        event="attributed_new_install",
                        confirmed_count=25,
                        pending_records=0,
                    ),
                    StageCount(
                        stage="outcome",
                        event="first_fulfilled_attributed_app_order",
                        confirmed_count=12,
                        pending_records=0,
                    ),
                ),
            ),
        )

    def test_batches_rows_and_uses_latest_as_of_reports_without_double_counting(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            delivery_path = Path(directory) / "delivery.sqlite"
            outcome_path = Path(directory) / "outcome.sqlite"
            self._create_delivery_database(delivery_path)
            self._create_outcome_database(outcome_path)

            metrics = compute_funnel_metrics(
                date(2026, 6, 4),
                "purchase",
                delivery_path,
                outcome_path,
            )

        self.assertEqual(len(metrics), 2)
        result = metrics[0]
        self.assertEqual((result.scope_id, result.ad_id), ("scope_1", "ad_1"))
        self.assertEqual(result.delivery_count, 2)
        self.assertEqual(result.impressions, 300)
        self.assertEqual(result.clicks, 40)
        self.assertEqual(result.spend_usd, Decimal("30"))
        self.assertEqual(result.ctr, Decimal(40) / Decimal(300))
        self.assertEqual(result.confirmed_outcomes, 4)
        self.assertEqual(result.outcome_status, "pending")
        self.assertIsNone(result.cost_per_confirmed_outcome)
        self.assertEqual(result.delivery_ids, ("delivery_1", "delivery_2"))
        self.assertEqual(result.outcome_report_ids, ("r2", "r4", "r5", "r6"))
        self.assertEqual(
            result.stage_counts,
            (
                StageCount("funnel", "lead", 32, 0),
                StageCount("outcome", "purchase", 4, 1),
            ),
        )

        zero_impression_result = metrics[1]
        self.assertEqual(
            (zero_impression_result.scope_id, zero_impression_result.ad_id),
            ("scope_2", "ad_2"),
        )
        self.assertIsNone(zero_impression_result.ctr)
        self.assertEqual(zero_impression_result.outcome_status, "unavailable")
        self.assertIsNone(zero_impression_result.cost_per_confirmed_outcome)

    def test_settled_revision_restores_complete_cost_and_ambiguous_revision_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            delivery_path = Path(directory) / "delivery.sqlite"
            outcome_path = Path(directory) / "outcome.sqlite"
            self._create_delivery_database(delivery_path)
            self._create_outcome_database(outcome_path)
            with closing(sqlite3.connect(str(outcome_path))) as connection:
                connection.execute(
                    "INSERT INTO outcome_reports VALUES (?, ?, ?, ?, ?, ?, ?)",
                    ("r7", "delivery_2", "purchase", "outcome", 3, "2026-06-04", None),
                )
                connection.commit()
            result = compute_funnel_metrics(
                date(2026, 6, 4), "purchase", delivery_path, outcome_path
            )[0]
            self.assertEqual(result.outcome_status, "confirmed")
            self.assertEqual(result.confirmed_outcomes, 7)
            self.assertEqual(result.cost_per_confirmed_outcome, Decimal(30) / Decimal(7))
            self.assertIn("r7", result.outcome_report_ids)
            self.assertNotIn("r5", result.outcome_report_ids)

            with closing(sqlite3.connect(str(outcome_path))) as connection:
                connection.execute(
                    "INSERT INTO outcome_reports VALUES (?, ?, ?, ?, ?, ?, ?)",
                    ("r8", "delivery_2", "purchase", "outcome", 2, "2026-06-04", None),
                )
                connection.commit()
            with self.assertRaisesRegex(ValueError, "ambiguous outcome revisions"):
                compute_funnel_metrics(
                    date(2026, 6, 4), "purchase", delivery_path, outcome_path
                )

    @staticmethod
    def _create_delivery_database(path):
        with closing(sqlite3.connect(str(path))) as connection:
            connection.execute(
                """
                CREATE TABLE delivery_report (
                    delivery_id TEXT,
                    scope_id TEXT,
                    ad_id TEXT,
                    delivery_date TEXT,
                    impressions INTEGER,
                    clicks INTEGER,
                    spend_usd REAL
                )
                """
            )
            connection.executemany(
                """
                INSERT INTO delivery_report VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    ("delivery_1", "scope_1", "ad_1", "2026-06-01", 100, 10, 10),
                    ("delivery_2", "scope_1", "ad_1", "2026-06-02", 200, 30, 20),
                    (
                        "delivery_future",
                        "scope_1",
                        "ad_1",
                        "2026-06-05",
                        900,
                        90,
                        90,
                    ),
                    ("delivery_zero", "scope_2", "ad_2", "2026-06-01", 0, 0, 5),
                ],
            )
            connection.commit()

    @staticmethod
    def _create_outcome_database(path):
        with closing(sqlite3.connect(str(path))) as connection:
            connection.execute(
                """
                CREATE TABLE outcome_reports (
                    report_id TEXT,
                    delivery_id TEXT,
                    event TEXT,
                    stage TEXT,
                    count INTEGER,
                    reported_on TEXT,
                    settles_on TEXT
                )
                """
            )
            connection.executemany(
                """
                INSERT INTO outcome_reports VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        "r1",
                        "delivery_1",
                        "purchase",
                        "outcome",
                        3,
                        "2026-06-01",
                        None,
                    ),
                    (
                        "r2",
                        "delivery_1",
                        "purchase",
                        "outcome",
                        4,
                        "2026-06-03",
                        None,
                    ),
                    (
                        "r3",
                        "delivery_1",
                        "purchase",
                        "outcome",
                        99,
                        "2026-06-05",
                        None,
                    ),
                    (
                        "r4",
                        "delivery_1",
                        "lead",
                        "funnel",
                        30,
                        "2026-06-01",
                        None,
                    ),
                    (
                        "r5",
                        "delivery_2",
                        "purchase",
                        "outcome",
                        None,
                        "2026-06-02",
                        "2026-06-06",
                    ),
                    (
                        "r6",
                        "delivery_2",
                        "lead",
                        "funnel",
                        2,
                        "2026-06-02",
                        None,
                    ),
                ],
            )
            connection.commit()


if __name__ == "__main__":
    unittest.main()
