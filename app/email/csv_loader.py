import csv
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, EmailStr, ValidationError


class ClientRecord(BaseModel):
    name: str
    email: EmailStr


@dataclass
class CSVImportResult:
    clients: list[ClientRecord]
    errors: list[str]
    duplicates: int


def load_clients_csv(file_path: str | Path) -> CSVImportResult:
    """
    Load and validate client records.

    Required columns:
        name,email

    Behavior:
        - Rejects invalid email addresses.
        - Rejects missing names.
        - Deduplicates by normalized email.
        - Reports malformed rows.
        - Does not modify the source CSV.
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")

    clients = []
    errors = []
    seen_emails = set()
    duplicates = 0

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("CSV file is empty or missing headers.")

        headers = {
            header.strip().lower()
            for header in reader.fieldnames
            if header
        }

        required = {"name", "email"}

        if not required.issubset(headers):
            raise ValueError(
                "CSV must contain 'name' and 'email' columns."
            )

        # Normalize column names.
        reader.fieldnames = [
            header.strip().lower() if header else ""
            for header in reader.fieldnames
        ]

        for row_number, row in enumerate(reader, start=2):

            name = (row.get("name") or "").strip()
            email = (row.get("email") or "").strip().lower()

            if not name:
                errors.append(
                    f"Row {row_number}: Missing client name."
                )
                continue

            try:
                client = ClientRecord(
                    name=name,
                    email=email,
                )

            except ValidationError:
                errors.append(
                    f"Row {row_number}: Invalid email address."
                )
                continue

            normalized_email = str(client.email).lower()

            if normalized_email in seen_emails:
                duplicates += 1
                continue

            seen_emails.add(normalized_email)
            clients.append(client)

    return CSVImportResult(
        clients=clients,
        errors=errors,
        duplicates=duplicates,
    )