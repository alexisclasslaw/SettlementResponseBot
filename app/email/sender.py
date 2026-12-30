import httpx

from app.config import get_settings
from app.microsoft.auth import get_access_token


def send_email(
    recipient: str,
    subject: str,
    html_body: str,
) -> bool:

    settings = get_settings()

    if not settings.enable_email_sending:
        print("EMAIL SENDING DISABLED")
        return False

    if settings.test_mode:
        if not settings.test_email:
            raise RuntimeError(
                "TEST_EMAIL must be configured."
            )

        if recipient.strip().lower() != settings.test_email.strip().lower():
            raise RuntimeError(
                "Test mode only permits sending to TEST_EMAIL."
            )

    else:
        if not settings.settlement_buttons_live:
            raise RuntimeError(
                "Production sending blocked: "
                "settlement response buttons are not live."
            )

    token = get_access_token()

    url = (
        "https://graph.microsoft.com/v1.0/users/"
        f"{settings.microsoft_sender_email}/sendMail"
    )

    payload = {
        "message": {
            "subject": subject,
            "body": {
                "contentType": "HTML",
                "content": html_body,
            },
            "toRecipients": [
                {
                    "emailAddress": {
                        "address": recipient,
                    }
                }
            ],
        },
        "saveToSentItems": True,
    }

        # Copy the designated paralegal on settlement emails.
    cc_email = settings.settlement_cc_email.strip()

    if not cc_email:
        raise RuntimeError(
            "SETTLEMENT_CC_EMAIL must be configured."
        )

    payload["message"]["ccRecipients"] = [
        {
            "emailAddress": {
                "address": cc_email,
            }
        }
    ]

    with httpx.Client(timeout=30.0) as client:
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
            "Microsoft Graph rejected the email request. "
            f"HTTP {response.status_code}"
        )

    return True