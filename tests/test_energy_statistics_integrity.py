"""Regression tests for timestamp-safe statistics."""
import importlib.util
from pathlib import Path
from datetime import datetime, timedelta, timezone
import unittest

spec = importlib.util.spec_from_file_location(
    "energy_statistics",
    Path(__file__).resolve().parents[1] / "custom_components/eloverblik/energy_statistics.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
hourly_points = module.hourly_points
cumulative_statistics = module.cumulative_statistics
validate_complete_periods = module.validate_complete_periods
api_calendar_date = module.api_calendar_date
denmark_timezone = module.DENMARK_TIMEZONE


def period(start, end, values):
    return {"timeInterval": {"start": start, "end": end}, "resolution": "PT1H",
            "Point": [{"position": p, "out_Quantity.quantity": str(v)} for p, v in values]}


class EnergyStatisticsTests(unittest.TestCase):
    def test_denmark_timezone_is_loaded_once_and_tracks_dst(self):
        self.assertEqual(denmark_timezone.key, "Europe/Copenhagen")
        winter = datetime(2026, 1, 15, 12, tzinfo=denmark_timezone)
        summer = datetime(2026, 7, 15, 12, tzinfo=denmark_timezone)
        self.assertEqual(winter.utcoffset(), timedelta(hours=1))
        self.assertEqual(summer.utcoffset(), timedelta(hours=2))

    def test_overlap_and_repeat(self):
        points = hourly_points([period("2026-12-10T00:00Z", "2026-12-10T03:00Z",
                                       [(1, 1), (2, 2), (3, 3)])])
        rows = cumulative_statistics([points, points], points[0][0], 100)
        self.assertEqual([r["sum"] for r in rows], [102, 105])
        self.assertEqual(cumulative_statistics([points], rows[-1]["start"], 105), [])

    def test_missing_hour_is_not_shifted(self):
        points = hourly_points([period("2026-12-10T00:00Z", "2026-12-10T03:00Z",
                                       [(1, 1), (3, 3)])])
        self.assertEqual(points[1][0]-points[0][0], timedelta(hours=2))
        self.assertEqual(len(cumulative_statistics([points])), 1)

    def test_missing_hour_can_be_retried_without_duplicate_import(self):
        initial = hourly_points([period("2026-12-10T00:00Z", "2026-12-10T03:00Z",
                                         [(1, 1), (3, 3)])])
        first_import = cumulative_statistics([initial], total=10)
        self.assertEqual([row["sum"] for row in first_import], [11])
        completed = hourly_points([period("2026-12-10T00:00Z", "2026-12-10T03:00Z",
                                          [(1, 1), (2, 2), (3, 3)])])
        retry = cumulative_statistics([completed], first_import[-1]["start"], first_import[-1]["sum"])
        self.assertEqual([row["sum"] for row in retry], [13, 16])

    def test_out_of_order_periods(self):
        a = period("2026-12-10T00:00Z", "2026-12-10T01:00Z", [(1, 1)])
        b = period("2026-12-10T01:00Z", "2026-12-10T02:00Z", [(1, 2)])
        self.assertEqual([r["sum"] for r in cumulative_statistics([hourly_points([b,a])])], [1,3])

    def test_conflicting_duplicates(self):
        a = period("2026-12-10T00:00Z", "2026-12-10T01:00Z", [(1, 1), (1, 2)])
        with self.assertRaises(ValueError):
            hourly_points([a])

    def test_dst(self):
        for start, end, count in [
            ("2026-03-29T00:00+01:00", "2026-03-30T00:00+02:00", 23),
            ("2026-10-25T00:00+02:00", "2026-10-26T00:00+01:00", 25),
        ]:
            points = hourly_points([period(start,end,[(i,1) for i in range(1,count+1)])])
            self.assertEqual(len(points), count)
            self.assertEqual(cumulative_statistics([points])[-1]["sum"], count)

    def test_reset_validation_rejects_missing_measurement(self):
        incomplete = period("2026-12-10T00:00Z", "2026-12-10T03:00Z",
                            [(1, 1), (3, 3)])
        with self.assertRaises(ValueError):
            validate_complete_periods([incomplete])

    def test_reset_validation_rejects_missing_quantity(self):
        incomplete = period("2026-12-10T00:00Z", "2026-12-10T02:00Z", [(1, 1)])
        incomplete["Point"].append({"position": "2"})
        with self.assertRaises(ValueError):
            validate_complete_periods([incomplete])

    def test_reset_validation_accepts_identical_overlapping_periods(self):
        first = period("2026-12-10T00:00Z", "2026-12-10T02:00Z", [(1, 1), (2, 2)])
        duplicate = period("2026-12-10T00:00Z", "2026-12-10T02:00Z", [(1, 1), (2, 2)])
        self.assertEqual(len(validate_complete_periods([first, duplicate])), 2)

    def test_conflicting_duplicates_across_series(self):
        stamp = datetime(2026, 12, 10, tzinfo=timezone.utc)
        with self.assertRaises(ValueError):
            cumulative_statistics([[(stamp, 1)], [(stamp, 2)]])

    def test_api_date_uses_danish_calendar_date(self):
        utc_instant = datetime(2026, 12, 10, 23, tzinfo=timezone.utc)
        self.assertEqual(api_calendar_date(utc_instant).isoformat(), "2026-12-11")
        self.assertEqual(
            api_calendar_date(
                datetime(2026, 3, 28, 23, tzinfo=timezone.utc)
            ).isoformat(),
            "2026-03-29",
        )
        self.assertEqual(
            api_calendar_date(
                datetime(2026, 10, 24, 22, tzinfo=timezone.utc)
            ).isoformat(),
            "2026-10-25",
        )


if __name__ == "__main__":
    unittest.main()
