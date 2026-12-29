from pathlib import Path

from app.email.csv_loader import load_clients_csv
from app.email.templates import render_settlement_email

from app.config import get_settings
def main():
    result = load_clients_csv(
        get_settings().clients_csv_path
    )

    if result.errors:
        raise RuntimeError(
            "CSV validation failed: "
            + "; ".join(result.errors)
        )

    if not result.clients:
        raise RuntimeError("No valid clients found.")

    client = result.clients[0]

    html = render_settlement_email(
        name=client.name,
        email=str(client.email),
    )

    output = Path("preview_settlement_email.html")
    output.write_text(html, encoding="utf-8")

    print("Preview generated successfully.")
    print(f"Client: {client.name}")
    print(f"File: {output.resolve()}")
    print("No emails were sent.")


if __name__ == "__main__":
    main()