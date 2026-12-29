import httpx

from app.microsoft.auth import get_access_token


# Replace with your actual SharePoint site URL.
SITE_URL = "https://migliacciolawfirmpllc.sharepoint.com"

LIST_NAME = "Settlement Responses"


def main():
    token = get_access_token()

    headers = {
        "Authorization": f"Bearer {token}",
    }

    from urllib.parse import urlparse

    parsed = urlparse(SITE_URL.rstrip("/"))

    hostname = parsed.hostname
    site_path = parsed.path

    if not hostname:
        raise ValueError(
            "Enter a valid SharePoint site URL."
        )

    with httpx.Client(timeout=30) as client:

        # Find SharePoint site.
        if not site_path or site_path == "/":
            site_endpoint = (
                "https://graph.microsoft.com/v1.0/sites/"
                f"{hostname}"
            )
        else:
            site_endpoint = (
                "https://graph.microsoft.com/v1.0/sites/"
                f"{hostname}:{site_path}"
            )

        site_response = client.get(
            site_endpoint,
            headers=headers,
        )

        site_response.raise_for_status()

        site = site_response.json()

        site_id = site["id"]

        print("\nSHAREPOINT_SITE_ID:")
        print(site_id)

        # Find SharePoint list.
        lists_response = client.get(
            f"https://graph.microsoft.com/v1.0/sites/"
            f"{site_id}/lists",
            headers=headers,
        )

        lists_response.raise_for_status()

        lists = lists_response.json().get("value", [])

        matching = [
            item
            for item in lists
            if item.get("displayName") == LIST_NAME
        ]

        if not matching:
            raise RuntimeError(
                f"Could not find list: {LIST_NAME}"
            )

        print("\nSHAREPOINT_LIST_ID:")
        print(matching[0]["id"])


if __name__ == "__main__":
    main()