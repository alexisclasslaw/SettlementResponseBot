import httpx

from app.config import get_settings
from app.microsoft.auth import get_access_token


def main():
    settings = get_settings()

    token = get_access_token()

    url = (
        "https://graph.microsoft.com/v1.0"
        f"/sites/{settings.sharepoint_site_id}"
        f"/lists/{settings.sharepoint_list_id}"
    )

    response = httpx.get(
        url,
        headers={
            "Authorization": f"Bearer {token}",
        },
        timeout=30,
    )

    print("HTTP status:", response.status_code)

    if response.status_code != 200:
        print("Graph error:", response.text)
        response.raise_for_status()

    data = response.json()

    print("Connection successful.")
    print("List:", data.get("displayName"))
    print("List ID:", data.get("id"))


if __name__ == "__main__":
    main()