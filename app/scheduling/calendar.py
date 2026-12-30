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
        # Require at least 60 minutes of advance notice.
    now = datetime.now(tz)

    earliest_allowed = now + timedelta(minutes=60)

    if requested_start < earliest_allowed:
        raise ValueError(
            "Appointments must be scheduled "
            "at least one hour in advance. "
            "Please select a later time."
        )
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
        "isReminderOn": True,
        "reminderMinutesBeforeStart": 30,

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
def notify_attorney_of_booking(
    client_name: str,
    client_email: str,
    phone: str,
    start_iso: str,
    event_id: str,
):
    """
    Notify the attorney after a callback
    has successfully been booked.
    """

    from html import escape

    settings = get_settings()

    token = get_access_token()

    appointment = datetime.fromisoformat(
        start_iso
    ).astimezone(
        ZoneInfo(settings.callback_timezone)
    )

    formatted_time = appointment.strftime(
        "%A, %B %d, %Y at %I:%M %p"
    )

    body = f"""
    <html>
    <body style="font-family:Arial,sans-serif;">

        <h2>New Settlement Telephone Callback</h2>

        <p>A client has scheduled a telephone callback.</p>

        <p>
            <strong>Client:</strong>
            {escape(client_name)}
        </p>

        <p>
            <strong>Email:</strong>
            {escape(client_email)}
        </p>

        <p>
            <strong>Telephone:</strong>
            {escape(phone)}
        </p>

        <p>
            <strong>Appointment:</strong>
            {escape(formatted_time)} Eastern
        </p>

        <p>
            The appointment has been added
            to your Microsoft 365 calendar.
        </p>

    </body>
    </html>
    """

    url = (
        "https://graph.microsoft.com/v1.0/users/"
        f"{settings.microsoft_sender_email}/sendMail"
    )

    payload = {
        "message": {
            "subject": "New Settlement Telephone Callback",
            "body": {
                "contentType": "HTML",
                "content": body,
            },
            "toRecipients": [
                {
                    "emailAddress": {
                        "address": settings.attorney_calendar_email
                    }
                }
            ],
        },
        "saveToSentItems": True,
    }
        # Copy the designated staff member on callback notifications.
    cc_email = settings.callback_notification_cc_email.strip()

    if cc_email:
        payload["message"]["ccRecipients"] = [
            {
                "emailAddress": {
                    "address": cc_email,
                }
            }
        ]

    with httpx.Client(timeout=30) as client:
        response = client.post(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    if response.status_code != 202:
        raise RuntimeError(
            "Attorney notification failed: "
            f"HTTP {response.status_code}"
        )

    return True