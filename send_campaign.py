import time

from app.config import get_settings
from app.email.csv_loader import load_clients_csv
from app.email.templates import render_settlement_email
from app.email.sender import send_email
from app.email.send_ledger import (
    already_sent,
    record_sent,
)


CSV_PATH = "data/clients.csv"


def main():
    settings = get_settings()

    print("\nSETTLEMENT RESPONSE BOT")
    print("=" * 55)

    if settings.test_mode:
        raise RuntimeError(
            "This command is for production mode only. "
            "Use test_send_email.py for testing."
        )

    result = load_clients_csv(CSV_PATH)

    if result.errors:
        raise RuntimeError(
            "CSV validation errors:\n"
            + "\n".join(result.errors)
        )

    if not result.clients:
        raise RuntimeError("No valid clients found.")

    if not settings.enable_email_sending:
        raise RuntimeError(
            "ENABLE_EMAIL_SENDING is false."
        )

    if not settings.settlement_buttons_live:
        raise RuntimeError(
            "Production sending is locked until "
            "the settlement response buttons are operational."
        )

    if not settings.campaign_id.strip():
        raise RuntimeError("CAMPAIGN_ID is required.")

    if not 1 <= settings.production_batch_limit <= 500:
        raise RuntimeError(
            "PRODUCTION_BATCH_LIMIT must be between 1 and 500."
        )

    if settings.email_delay_seconds < 2:
        raise RuntimeError(
            "EMAIL_DELAY_SECONDS must be at least 2."
        )

    pending = []

    for client in result.clients:
        email = str(client.email).lower().strip()

        if already_sent(settings.campaign_id, email):
            continue

        pending.append(client)

    batch = pending[:settings.production_batch_limit]

    print(f"Campaign: {settings.campaign_id}")
    print(f"Sender: {settings.microsoft_sender_email}")
    print(f"CSV recipients: {len(result.clients)}")
    print(f"Duplicates removed: {result.duplicates}")
    print(f"Previously submitted: {len(result.clients) - len(pending)}")
    print(f"Pending: {len(pending)}")
    print(f"Current batch: {len(batch)}")

    if not batch:
        print("\nNothing to send.")
        return

    print("\nRecipient preview:")

    for client in batch[:10]:
        print(f"  {client.name} <{client.email}>")

    if len(batch) > 10:
        print(f"  ... and {len(batch) - 10} more")

    print("\nWARNING: This will send real emails.")

    confirmation = input(
        "\nType SEND PRODUCTION to continue: "
    )

    if confirmation != "SEND PRODUCTION":
        print("Canceled. No emails sent.")
        return

    sent = 0
    failed = 0

    for index, client in enumerate(batch, start=1):

        email = str(client.email).lower().strip()

        print(
            f"\n[{index}/{len(batch)}] Processing {email}"
        )

        try:
            html = render_settlement_email(
                name=client.name,
                email=str(client.email),
            )

            success = send_email(
                recipient=email,
                subject=settings.settlement_email_subject,
                html_body=html,
            )

            if not success:
                raise RuntimeError("Sending was disabled.")

            record_sent(
                campaign_id=settings.campaign_id,
                email=email,
                name=client.name,
            )

            sent += 1
            print("ACCEPTED BY GRAPH")

        except Exception as exc:
            failed += 1

            print(
                f"FAILED OR UNCERTAIN: {type(exc).__name__}: {exc}"
            )

            # Stop rather than risk duplicate sends after
            # an ambiguous network or database failure.
            print("Campaign stopped for investigation.")
            break

        time.sleep(settings.email_delay_seconds)

    print("\n" + "=" * 55)
    print("CAMPAIGN SUMMARY")
    print("=" * 55)

    print(f"Accepted by Graph: {sent}")
    print(f"Failed or uncertain: {failed}")
    print(f"Remaining before run: {len(pending)}")


if __name__ == "__main__":
    main()