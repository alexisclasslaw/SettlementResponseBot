import httpx

from app.config import get_settings
from app.microsoft.auth import get_access_token


def main():

    settings = get_settings()

    token = get_access_token()

    url = (
        "https://graph.microsoft.com/v1.0/users/"
        f"{settings.attorney_calendar_email}"
        "/calendar"
    )

    response = httpx.get(
        url,
        headers={
            "Authorization": f"Bearer {token}",
        },
        timeout=30,
    )

    print("HTTP status:", response.status_code)

    response.raise_for_status()

    print("Attorney calendar accessible.")
    print("No appointment was created.")


if __name__ == "__main__":
    main()