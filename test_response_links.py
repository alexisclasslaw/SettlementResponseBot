from app.config import get_settings
from app.email.csv_loader import load_clients_csv
from app.responses.tokens import create_response_token


def main():

    settings = get_settings()

    result = load_clients_csv("data/clients.csv")

    if result.errors:
        raise RuntimeError(
            "CSV validation errors: "
            + "; ".join(result.errors)
        )

    if len(result.clients) != 1:
        raise RuntimeError(
            "Local test requires exactly one client."
        )

    client = result.clients[0]

    token = create_response_token(
        email=str(client.email),
        campaign_id=settings.campaign_id,
    )

    base_url = settings.public_base_url.rstrip("/")

    print("\nSETTLEMENT RESPONSE TEST:")
    print(
        f"{base_url}/respond?token={token}"
    )



if __name__ == "__main__":
    main()