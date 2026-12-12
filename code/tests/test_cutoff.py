import unittest
from datetime import date, datetime

from evidence.cutoff import is_on_or_before_cutoff, is_pending_record, validate_as_of


class CutoffTests(unittest.TestCase):
    def test_includes_records_on_cutoff_and_excludes_later_records(self):
        cutoff_date = date(2026, 6, 5)

        self.assertTrue(is_on_or_before_cutoff(cutoff_date, cutoff_date))
        self.assertFalse(
            is_on_or_before_cutoff(date(2026, 6, 6), cutoff_date)
        )

    def test_marks_unsettled_or_null_count_records_as_pending(self):
        cutoff_date = date(2026, 6, 5)

        self.assertTrue(is_pending_record(None, None, cutoff_date))
        self.assertTrue(
            is_pending_record(3, date(2026, 6, 6), cutoff_date)
        )
        self.assertFalse(
            is_pending_record(3, date(2026, 6, 5), cutoff_date)
        )
        self.assertFalse(is_pending_record(0, None, cutoff_date))

    def test_rejects_datetime_as_a_cutoff_date(self):
        with self.assertRaisesRegex(TypeError, "as_of must be a date"):
            validate_as_of(datetime(2026, 6, 5))


if __name__ == "__main__":
    unittest.main()
