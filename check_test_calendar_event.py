import httpx

from app.config import get_settings
from app.microsoft.auth import get_access_token
from app.responses.database import connect


def main():

    settings = get_settings()

    with connect() as db:
        rows = db.execute("""
            SELECT *
            FROM callback_bookings
            WHERE calendar_event_id IS NOT NULL
            ORDER BY created_at DESC
        """).fetchall()

    if not rows:
        print("No recorded calendar events.")
        return

    token = get_access_token()

    for row in rows:

        url = (
            "https://graph.microsoft.com/v1.0/users/"
            f"{settings.attorney_calendar_email}"
            "/events/"
            f"{row['calendar_event_id']}"
        )

        response = httpx.get(
            url,
            headers={
                "Authorization": f"Bearer {token}",
            },
            timeout=30,
        )

        print("\nBooking:", row["booking_id"])
        print("SQLite status:", row["status"])
        print("Graph HTTP status:", response.status_code)

        if response.status_code == 200:
            event = response.json()
            print("Graph event still exists.")
            print("Subject:", event.get("subject"))
            print("Start:", event.get("start"))

        elif response.status_code == 404:
            print("Graph event no longer exists.")

        else:
            print("Graph error:", response.text)


if __name__ == "__main__":
    main()