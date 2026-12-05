"""Outage windows and pre-cooling decisions. Pure Python."""
from datetime import timedelta, timezone


def current_or_next_window(start, end, recurrence, weekdays, now, utc_offset_hours=5.0):
    """(start, end) of the outage running now or coming next, else None. Inputs are aware datetimes."""
    duration = end - start
    if recurrence == "once":
        return (start, end) if end > now else None
    tz = timezone(timedelta(hours=utc_offset_hours))
    first = start.astimezone(tz)
    day = max(first.date(), (now - duration).astimezone(tz).date())
    for offset in range(0, 9):
        candidate = first.replace(year=day.year, month=day.month, day=day.day) + timedelta(days=offset)
        if recurrence == "weekly" and candidate.weekday() not in weekdays:
            continue
        if candidate + duration > now:
            return candidate, candidate + duration
    return None


def ac_decision(is_on, temperature_c, now, window, target_c, lead_min):
    """AC state around one outage window: pre-cool before it, off during it."""
    if window is None:
        return is_on, ""
    start, end = window
    if start <= now < end:
        return False, "Outage in progress."
    if start - timedelta(minutes=lead_min) <= now < start and temperature_c is not None:
        if temperature_c > target_c:
            return True, f"Pre-cooling to {target_c:g} °C before the outage."
        if temperature_c <= target_c - 0.5:
            return False, f"Pre-cool target {target_c:g} °C reached."
    return is_on, ""
