from app.config import get_settings
from app.email.csv_loader import load_clients_csv
from app.email.templates import render_settlement_email
from app.email.sender import send_email

from app.config import get_settings
def main():
    settings = get_settings()

    if not settings.enable_email_sending:
        raise RuntimeError(
            "Email sending is disabled in .env."
        )

    if not settings.test_mode:
        raise RuntimeError(
            "TEST_MODE must be true for this script."
        )

    if not settings.test_email:
        raise RuntimeError(
            "TEST_EMAIL is missing."
        )

    result = load_clients_csv(
        get_settings().clients_csv_path
    )

    if result.errors:
        raise RuntimeError(
            "CSV validation failed: "
            + "; ".join(result.errors)
        )

    if len(result.clients) != 1:
        raise RuntimeError(
            "Test sending requires exactly one CSV client."
        )

    client = result.clients[0]

    # Prevent accidentally sending a different client's
    # confidential settlement information to the test inbox.
    if str(client.email).lower() != settings.test_email.lower():
        raise RuntimeError(
            "CSV recipient must match TEST_EMAIL."
        )

    html = render_settlement_email(
        name=client.name,
        email=str(client.email),
    )

    print("\nSETTLEMENT EMAIL TEST")
    print("=" * 45)
    print(f"From: {settings.microsoft_sender_email}")
    print(f"To: {settings.test_email}")
    print(f"Subject: {settings.settlement_email_subject}")
    print("Mode: TEST ONLY")
    print("=" * 45)

    confirmation = input(
        "\nType SEND TEST to send one email: "
    )

    if confirmation != "SEND TEST":
        print("Canceled. No email sent.")
        return

    sent = send_email(
        recipient=settings.test_email,
        subject=settings.settlement_email_subject,
        html_body=html,
    )

    if sent:
        print(
            "\nSUCCESS: Microsoft Graph accepted "
            "the test email."
        )


if __name__ == "__main__":
    main()