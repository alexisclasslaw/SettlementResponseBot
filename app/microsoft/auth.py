from msal import ConfidentialClientApplication

from app.config import get_settings


def get_access_token() -> str:
    settings = get_settings()

    if not all([
        settings.microsoft_tenant_id,
        settings.microsoft_client_id,
        settings.microsoft_client_secret,
    ]):
        raise RuntimeError(
            "Microsoft Graph credentials are not configured."
        )

    authority = (
        "https://login.microsoftonline.com/"
        f"{settings.microsoft_tenant_id}"
    )

    app = ConfidentialClientApplication(
        client_id=settings.microsoft_client_id,
        authority=authority,
        client_credential=settings.microsoft_client_secret,
    )

    result = app.acquire_token_for_client(
        scopes=["https://graph.microsoft.com/.default"]
    )

    token = result.get("access_token")

    if not token:
        raise RuntimeError(
            "Microsoft Graph authentication failed: "
            f"{result.get('error', 'unknown error')}"
        )

    return token