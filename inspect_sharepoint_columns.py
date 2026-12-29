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
        "/columns"
    )

    response = httpx.get(
        url,
        headers={
            "Authorization": f"Bearer {token}",
        },
        timeout=30,
    )

    response.raise_for_status()

    columns = response.json().get("value", [])

    print("\nSHAREPOINT LIST COLUMNS")
    print("=" * 60)

    for column in columns:
        print(
            f"Display: {column.get('displayName')} | "
            f"Internal: {column.get('name')} | "
            f"Required: {column.get('required')}"
        )


if __name__ == "__main__":
    main()