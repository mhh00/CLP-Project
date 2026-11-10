import unittest
from datetime import datetime, timedelta, timezone

from time_utils import (
    BAHRAIN_TIMEZONE,
    as_utc_datetime,
    format_bahrain_datetime,
    serialize_utc_datetime,
    to_bahrain_time,
)


class TimeUtilityTests(unittest.TestCase):

    def test_naive_sqlite_datetime_is_treated_as_utc(self):
        stored_value = datetime(2026, 11, 10, 9, 15, 0)

        converted = to_bahrain_time(stored_value)

        self.assertEqual(
            converted,
            datetime(2026, 11, 10, 12, 15, 0, tzinfo=BAHRAIN_TIMEZONE)
        )

    def test_utc_datetime_is_converted_to_bahrain_time(self):
        stored_value = datetime(
            2026, 11, 10, 9, 15, 0,
            tzinfo=timezone.utc
        )

        self.assertEqual(
            format_bahrain_datetime(stored_value),
            "10 Nov 2026, 12:15"
        )

    def test_other_aware_timezone_is_normalized_before_display(self):
        source_timezone = timezone(timedelta(hours=-4))
        stored_value = datetime(
            2026, 11, 10, 5, 15, 0,
            tzinfo=source_timezone
        )

        self.assertEqual(
            format_bahrain_datetime(stored_value),
            "10 Nov 2026, 12:15"
        )

    def test_utc_serialization_adds_z_suffix(self):
        stored_value = datetime(
            2026, 11, 10, 12, 15, 0,
            tzinfo=timezone.utc
        )

        self.assertEqual(
            serialize_utc_datetime(stored_value),
            "2026-11-10T12:15:00Z"
        )

    def test_naive_datetime_serializes_as_utc(self):
        stored_value = datetime(2026, 11, 10, 9, 15, 0)

        self.assertEqual(
            serialize_utc_datetime(stored_value),
            "2026-11-10T09:15:00Z"
        )

    def test_none_values_remain_none(self):
        self.assertIsNone(as_utc_datetime(None))
        self.assertIsNone(to_bahrain_time(None))
        self.assertIsNone(format_bahrain_datetime(None))
        self.assertIsNone(serialize_utc_datetime(None))


if __name__ == "__main__":
    unittest.main()
