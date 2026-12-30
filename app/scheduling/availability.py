from datetime import datetime, timedelta, time, date
from zoneinfo import ZoneInfo

import httpx

from app.config import get_settings
from app.microsoft.auth import get_access_token


GRAPH_BASE = "https://graph.microsoft.com/v1.0"


# FINAL SETTLEMENT CALLBACK WINDOW
ALLOWED_CALLBACK_DATES = {
    date(2027, 1, day)
    for day in list(range(4, 9)) + list(range(11, 16))
}

def get_calendar_events(start, end):
    """
    Retrieve the attorney's calendar events.

    Read-only operation.
    """

    settings = get_settings()

    if not settings.attorney_calendar_email:
        raise RuntimeError(
            "ATTORNEY_CALENDAR_EMAIL is not configured."
        )

    token = get_access_token()

    email = settings.attorney_calendar_email

    url = (
        f"{GRAPH_BASE}/users/{email}"
        "/calendar/calendarView"
    )

    events = []

    params = {
        "startDateTime": start.isoformat(),
        "endDateTime": end.isoformat(),
        "$select": (
            "id,subject,start,end,showAs,"
            "isCancelled,categories"
        ),
        "$top": "100",
    }

    with httpx.Client(timeout=30) as client:

        while url:

            response = client.get(
                url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Prefer": (
                        'outlook.timezone="Eastern Standard Time"'
                    ),
                },
                params=params,
            )

            response.raise_for_status()

            data = response.json()

            events.extend(data.get("value", []))

            url = data.get("@odata.nextLink")

            params = None

    return events


def should_ignore_event(event):
    """
    Ignore only explicitly identified PTO
    and parental leave blocks.

    Do not ignore ordinary meetings.
    """

    subject = (
        event.get("subject") or ""
    ).strip().lower()

    categories = [
        str(category).strip().lower()
        for category in event.get("categories", [])
    ]

    ignored_terms = (
        "pto",
        "paid time off",
        "parental leave",
        "paternity leave",
        "maternity leave",
    )

    if any(term in subject for term in ignored_terms):
        return True

    if any(
        term in category
        for category in categories
        for term in ignored_terms
    ):
        return True

    return False


def parse_graph_datetime(value):
    """
    Convert Microsoft Graph date/time values
    into timezone-aware Python datetimes.
    """

    settings = get_settings()

    tz = ZoneInfo(settings.callback_timezone)

    text = value["dateTime"]

    # Microsoft Graph may return seven fractional
    # digits; Python accepts up to six.
    if "." in text:
        prefix, remainder = text.split(".", 1)

        fraction = remainder.split("+")[0].split("-")[0]

        if fraction.endswith("Z"):
            fraction = fraction[:-1]

        text = prefix + "." + fraction[:6]

    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)

    return dt.astimezone(tz)


def is_slot_available(start, end, events):

    for event in events:

        if event.get("isCancelled"):
            continue

        if should_ignore_event(event):
            continue

        status = (
            event.get("showAs") or ""
        ).lower()

        if status == "free":
            continue

        event_start = parse_graph_datetime(
            event["start"]
        )

        event_end = parse_graph_datetime(
            event["end"]
        )

        if start < event_end and end > event_start:
            return False

    return True


def get_available_slots():

    settings = get_settings()

    tz = ZoneInfo(settings.callback_timezone)

    now = datetime.now(tz)

        # FINAL CALLBACK RULE:
    # Appointments must start at least 60 minutes
    # after the current time.
    earliest_allowed = now + timedelta(minutes=60)

    duration = timedelta(
        minutes=settings.callback_duration_minutes
    )

    end_window = datetime.combine(
        max(ALLOWED_CALLBACK_DATES) + timedelta(days=1),
        time.min,
        tzinfo=tz,
    )

    if now >= end_window:
        return []

    events = get_calendar_events(
        now,
        end_window,
    )

    slots = []

    for day in sorted(ALLOWED_CALLBACK_DATES):
        # Only offer dates approved for settlement callbacks.
        if day not in ALLOWED_CALLBACK_DATES:
            continue
        # Monday through Friday only.
        if day.weekday() >= 5:
            continue

        # New Year's Eve and New Year's Day.
        if (day.month, day.day) in {
            (12, 31),
            (1, 1),
        }:
            continue

        current = datetime.combine(
            day,
            time(settings.callback_start_hour),
            tzinfo=tz,
        )

        closing = datetime.combine(
            day,
            time(settings.callback_end_hour),
            tzinfo=tz,
        )

        while current + duration <= closing:

            slot_end = current + duration

            if (
                current >= earliest_allowed
                and is_slot_available(
                    current,
                    slot_end,
                    events,
                )
            ):

                slots.append({
                    "start": current.isoformat(),
                    "end": slot_end.isoformat(),
                })

            current += duration

    return slots