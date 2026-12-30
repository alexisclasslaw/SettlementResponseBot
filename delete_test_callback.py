import httpx

from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.microsoft.auth import get_access_token
from app.responses.database import connect


TARGET_DATE = "2026-01-04"
TARGET_TIME = "16:00"


def main():
    settings = get_settings()

    tz = ZoneInfo("America/New_York")

    with connect() as db:
        rows = db.execute(
            """
            SELECT *
            FROM callback_bookings
            WHERE status = 'scheduled'
              AND calendar_event_id IS NOT NULL
            """
        ).fetchall()

    matches = []

    for row in rows:
        start = datetime.fromisoformat(
            row["start_time"]
        ).astimezone(tz)

        if (
            start.strftime("%Y-%m-%d") == TARGET_DATE
            and start.strftime("%H:%M") == TARGET_TIME
        ):
            matches.append(dict(row))

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one matching test appointment; "
            f"found {len(matches)}. Nothing deleted."
        )

    booking = matches[0]

    print("\nTEST APPOINTMENT")
    print("=" * 50)

    print("Client:", booking["client_name"])
    print("Date:", TARGET_DATE)
    print("Time:", TARGET_TIME, "Eastern")
    print("Event ID:", booking["calendar_event_id"])

    confirmation = input(
        "\nType DELETE TEST APPOINTMENT to continue: "
    )

    if confirmation != "DELETE TEST APPOINTMENT":
        print("Canceled.")
        return

    token = get_access_token()

    url = (
        "https://graph.microsoft.com/v1.0/users/"
        f"{settings.attorney_calendar_email}"
        "/events/"
        f"{booking['calendar_event_id']}"
    )

    response = httpx.delete(
        url,
        headers={
            "Authorization": f"Bearer {token}",
        },
        timeout=30,
    )

    if response.status_code != 204:
        print("Microsoft Graph error:", response.status_code)
        print(response.text)
        response.raise_for_status()

    print("Calendar appointment deleted successfully.")

    # Preserve an audit record instead of deleting
    # the booking from SQLite.
    with connect() as db:
        db.execute(
            """
            UPDATE callback_bookings
            SET status = 'cancelled'
            WHERE booking_id = ?
              AND calendar_event_id = ?
            """,
            (
                booking["booking_id"],
                booking["calendar_event_id"],
            ),
        )

        db.commit()

    print("Booking marked cancelled in SQLite.")
    print("Cleanup complete.")


if __name__ == "__main__":
    main()