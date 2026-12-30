import time

from app.config import get_settings
from app.email.csv_loader import load_clients_csv
from app.email.templates import render_settlement_email
from app.email.sender import send_email


def main():

    settings = get_settings()

    result = load_clients_csv(
        settings.clients_csv_path
    )

    if result.errors:
        raise RuntimeError(
            "CSV validation failed:\n"
            + "\n".join(result.errors)
        )

    if not result.clients:
        raise RuntimeError("No recipients found.")

    if not settings.enable_email_sending:
        raise RuntimeError(
            "ENABLE_EMAIL_SENDING is false."
        )

    if not settings.settlement_buttons_live:
        raise RuntimeError(
            "Settlement buttons are not enabled."
        )

    print("\nTEST CAMPAIGN RESEND")
    print("=" * 50)

    print("Campaign:", settings.campaign_id)
    print("Sender:", settings.microsoft_sender_email)
    print("Recipients:", len(result.clients))

    for client in result.clients:
        print(f" - {client.name} <{client.email}>")

    print(
        "\nWARNING: This bypasses the sending ledger "
        "for this test run."
    )

    confirmation = input(
        "\nType RESEND TEST EMAILS to continue: "
    )

    if confirmation != "RESEND TEST EMAILS":
        print("Canceled.")
        return

    for client in result.clients:

        email = str(client.email).strip().lower()

        html = render_settlement_email(
            name=client.name,
            email=email,
        )

        success = send_email(
            recipient=email,
            subject=settings.settlement_email_subject,
            html_body=html,
        )

        if not success:
            raise RuntimeError(
                f"Email sending failed for {email}"
            )

        print("SENT:", email)

        time.sleep(settings.email_delay_seconds)

    print("\nTest resend completed.")


if __name__ == "__main__":
    main()