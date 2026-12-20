"""Timestamp-safe hourly energy statistics helpers (no HA dependencies)."""
from datetime import datetime, timedelta, timezone
from math import isfinite
from zoneinfo import ZoneInfo

DENMARK_TIMEZONE = ZoneInfo("Europe/Copenhagen")


def api_calendar_date(value):
    """Convert API date inputs to Danish calendar dates."""
    if value.tzinfo is None:
        return value.date()
    return value.astimezone(DENMARK_TIMEZONE).date()


def hourly_points(periods):
    """Return unique UTC hour starts and quantities from API periods."""
    result = {}
    for period in periods:
        interval = period["timeInterval"]
        start, end = (
            datetime.fromisoformat(interval[key].replace("Z", "+00:00"))
            for key in ("start", "end")
        )
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("Missing timezone in hourly period")
        start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
        hour = timedelta(hours=1)
        if start.minute or start.second or start.microsecond or end <= start or (end-start) % hour:
            raise ValueError("Invalid hourly interval")
        if period.get("resolution", "PT1H") != "PT1H":
            raise ValueError("Unexpected hourly resolution")
        for point in period.get("Point", []):
            position = int(point["position"])
            stamp = start + (position-1)*hour
            if position < 1 or stamp >= end:
                raise ValueError("Hourly point outside period")
            quantity = point.get("out_Quantity.quantity")
            if quantity is None:
                quantity = point.get("out_Quantity", {}).get("quantity")
            if quantity is None:
                continue
            value = float(quantity)
            if not isfinite(value) or value < 0:
                raise ValueError("Invalid consumption quantity")
            if stamp in result and result[stamp] != value:
                raise ValueError("Conflicting hourly quantities")
            result[stamp] = value
    return sorted(result.items())


def validate_complete_periods(periods):
    """Reject API periods that omit or repeat an hourly position."""
    periods = list(periods)
    points = hourly_points(periods)
    for period in periods:
        interval = period["timeInterval"]
        start = datetime.fromisoformat(interval["start"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(interval["end"].replace("Z", "+00:00"))
        duration = end.astimezone(timezone.utc) - start.astimezone(timezone.utc)
        expected = int(duration / timedelta(hours=1))
        positions = [int(point["position"]) for point in period.get("Point", [])]
        if len(positions) != len(set(positions)):
            raise ValueError("Duplicate hourly position")
        if set(positions) != set(range(1, expected + 1)):
            raise ValueError("Missing hourly position")

        def has_quantity(point):
            nested = point.get("out_Quantity")
            return point.get("out_Quantity.quantity") is not None or (
                isinstance(nested, dict) and nested.get("quantity") is not None
            )

        if not all(has_quantity(point) for point in period.get("Point", [])):
            raise ValueError("Missing hourly quantity")
    return points


def cumulative_statistics(series, last_start=None, total=0):
    """Build ordered cumulative values; stop at gaps so they can be retried."""
    points = {}
    for items in series:
        for stamp, value in items:
            if last_start is not None and stamp <= last_start:
                continue
            if stamp in points and points[stamp] != value:
                raise ValueError("Conflicting hourly quantities across series")
            points[stamp] = value
    rows = []
    previous = last_start
    for stamp, value in sorted(points.items()):
        if previous is not None and stamp != previous + timedelta(hours=1):
            break
        total += value
        rows.append({"start": stamp, "sum": total})
        previous = stamp
    return rows
