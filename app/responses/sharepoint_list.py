import hashlib

import httpx

from app.config import get_settings
from app.microsoft.auth import get_access_token


GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def get_client_key(campaign_id: str, email: str) -> str:
    value = f"{campaign_id}:{email.strip().lower()}"

    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def graph_request(method: str, url: str, **kwargs):
    token = get_access_token()

    with httpx.Client(timeout=30.0) as client:
        response = client.request(
            method,
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            **kwargs,
        )

    if response.is_error:
        print("\nMICROSOFT GRAPH ERROR")
        print("=" * 60)
        print("HTTP Status:", response.status_code)
        print("Method:", method)
        print("URL:", url)
        print("Response:", response.text)
        print("=" * 60)

        response.raise_for_status()

    return response


def sync_decision_to_list(
    response_id: str,
    campaign_id: str,
    email: str,
    name: str,
    decision: str,
    submitted_at: str,
):
    settings = get_settings()

    if not settings.sharepoint_site_id:
        raise RuntimeError("SHAREPOINT_SITE_ID is missing.")

    if not settings.sharepoint_list_id:
        raise RuntimeError("SHAREPOINT_LIST_ID is missing.")

    if decision not in {"accepted", "rejected"}:
        raise ValueError("Invalid settlement decision.")

    base_url = (
        f"{GRAPH_BASE}/sites/{settings.sharepoint_site_id}"
        f"/lists/{settings.sharepoint_list_id}"
    )

    client_key = get_client_key(campaign_id, email)

    # Retrieve list items, following all result pages.
    items = []
    next_url = f"{base_url}/items"

    params = {
        "$expand": "fields",
        "$top": "200",
    }

    while next_url:
        response = graph_request(
            "GET",
            next_url,
            params=params,
        )

        data = response.json()
        items.extend(data.get("value", []))

        next_url = data.get("@odata.nextLink")
        params = None

    existing = None

    for item in items:
        fields = item.get("fields", {})

        if fields.get("Title") == client_key:
            existing = item
            break

    fields = {
        "Title": client_key,
        "ClientName": name,
        "Email": email.strip().lower(),
        "CampaignID": campaign_id,
        "Decision": decision,
        "ResponseID": response_id,
        "SubmittedAt": submitted_at,
    }

    if existing:
        graph_request(
            "PATCH",
            f"{base_url}/items/{existing['id']}/fields",
            json=fields,
        )

        return "updated"

    graph_request(
        "POST",
        f"{base_url}/items",
        json={"fields": fields},
    )

    return "created"