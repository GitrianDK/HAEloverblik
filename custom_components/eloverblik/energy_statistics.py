"""Timestamp-safe hourly energy statistics helpers (no HA dependencies)."""
from datetime import datetime, timedelta, timezone
from math import isfinite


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
