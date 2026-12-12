import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from data_access.ad_limits_accessor import load_ad_limits


class AdLimitsAccessorTests(unittest.TestCase):
    def test_filters_by_effective_and_reported_dates(self):
        limits = load_ad_limits(
            "scope_1017", "ad_50", date(2026, 12, 16)
        )

        self.assertEqual(
            [limit.limit_id for limit in limits],
            ["ad-limit_428", "ad-limit_429"],
        )
        self.assertEqual(limits[0].max_spend_usd, Decimal("125.0"))
        self.assertEqual(limits[1].max_spend_usd, Decimal("0.0"))
        self.assertEqual(limits[1].remaining_capacity, 0)
        self.assertEqual(limits[1].effective_on, date(2026, 12, 16))

    def test_excludes_effective_limit_not_yet_in_force(self):
        limits = load_ad_limits(
            "scope_1017", "ad_50", date(2026, 12, 17)
        )

        self.assertEqual(
            [limit.limit_id for limit in limits],
            ["ad-limit_428", "ad-limit_429"],
        )

    def test_excludes_limit_reported_after_cutoff(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "limits.sqlite"
            connection = sqlite3.connect(str(database_path))
            connection.execute(
                """
                CREATE TABLE ad_limits (
                    limit_id TEXT,
                    scope_id TEXT,
                    ad_id TEXT,
                    max_spend_usd REAL,
                    remaining_capacity INTEGER,
                    effective_on TEXT,
                    reported_on TEXT,
                    reason TEXT
                )
                """
            )
            connection.executemany(
                "INSERT INTO ad_limits VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    ("visible", "scope_x", "ad_x", 25, None,
                     "2026-06-04", "2026-06-05", "Visible by cutoff"),
                    ("unreported", "scope_x", "ad_x", 50, None,
                     "2026-06-04", "2026-06-06", "Reported after cutoff"),
                ],
            )
            connection.commit()
            connection.close()

            limits = load_ad_limits(
                "scope_x", "ad_x", date(2026, 6, 5), database_path
            )

        self.assertEqual([limit.limit_id for limit in limits], ["visible"])

    def test_returns_empty_list_when_no_limits_match(self):
        self.assertEqual(
            load_ad_limits("scope_unknown", "ad_unknown", date(2026, 6, 5)),
            [],
        )


if __name__ == "__main__":
    unittest.main()
