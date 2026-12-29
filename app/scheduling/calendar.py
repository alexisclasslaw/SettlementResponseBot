import re
import uuid

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from app.config import get_settings
from app.microsoft.auth import get_access_token
from app.scheduling.availability import get_available_slots


from app.scheduling.booking_ledger import (
    get_existing_booking,
    reserve_booking,
    mark_booking_complete,
)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def normalize_phone(phone: str) -> str:

    phone = phone.strip()

    if not re.fullmatch(r"[+()\d\s.-]{7,30}", phone):
        raise ValueError("Invalid phone number.")

    digits = re.sub(r"\D", "", phone)

    if not 10 <= len(digits) <= 15:
        raise ValueError("Invalid phone number.")

    return phone


def book_callback(
    client_name: str,
    client_email: str,
    phone: str,
    start_iso: str,
    campaign_id: str,
):

    settings = get_settings()

    if not settings.enable_calendar_booking:
        raise RuntimeError(
            "Calendar booking is disabled."
        )

    phone = normalize_phone(phone)

    tz = ZoneInfo(settings.callback_timezone)

    requested_start = datetime.fromisoformat(
        start_iso
    )

    if requested_start.tzinfo is None:
        raise ValueError(
            "Appointment time must include a timezone."
        )

    requested_start = requested_start.astimezone(tz)

    requested_end = requested_start + timedelta(
        minutes=settings.callback_duration_minutes
    )

    # Check for an existing client booking.
    existing = get_existing_booking(
        campaign_id,
        client_email,
    )

    if existing:
        raise ValueError(
            "A callback has already been requested "
            "for this settlement."
        )

    # Recheck attorney availability.
    available = get_available_slots()

    matching = any(
        slot["start"] == requested_start.isoformat()
        for slot in available
    )

    if not matching:
        raise ValueError(
            "That appointment is no longer available."
        )

    booking_id = reserve_booking(
        campaign_id=campaign_id,
        email=client_email,
        client_name=client_name,
        phone=phone,
        start_time=requested_start.isoformat(),
        end_time=requested_end.isoformat(),
    )

    if not booking_id:
        raise ValueError(
            "A callback has already been requested."
        )

    token = get_access_token()

    url = (
        f"{GRAPH_BASE}/users/"
        f"{settings.attorney_calendar_email}"
        "/calendar/events"
    )

    event = {
        "subject": "Settlement Client Telephone Callback",
        "start": {
            "dateTime": requested_start.strftime(
                "%Y-%m-%dT%H:%M:%S"
            ),
            "timeZone": "Eastern Standard Time",
        },
        "end": {
            "dateTime": requested_end.strftime(
                "%Y-%m-%dT%H:%M:%S"
            ),
            "timeZone": "Eastern Standard Time",
        },
        "body": {
            "contentType": "Text",
            "content": (
                "Settlement telephone callback\n\n"
                f"Client: {client_name}\n"
                f"Email: {client_email}\n"
                f"Phone: {phone}\n\n"
                "Call the client at the scheduled time."
            ),
        },
        "showAs": "busy",
        "isOnlineMeeting": False,

        # Reuse the booking ID for retry protection.
        "transactionId": booking_id,
    }

    with httpx.Client(timeout=30) as client:

        response = client.post(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json=event,
        )

    response.raise_for_status()

    event_id = response.json()["id"]

    mark_booking_complete(
        booking_id,
        event_id,
    )

    return {
        "booking_id": booking_id,
        "event_id": event_id,
        "start": requested_start.isoformat(),
        "end": requested_end.isoformat(),
    }