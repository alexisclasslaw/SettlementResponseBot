import sqlite3
from pathlib import Path


DB_PATH = Path("data/settlement_send_ledger.sqlite3")


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS sent_emails (
            campaign_id TEXT NOT NULL,
            email TEXT NOT NULL,
            name TEXT NOT NULL,
            sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (campaign_id, email)
        )
        """
    )

    connection.commit()

    return connection


def already_sent(campaign_id: str, email: str) -> bool:
    with connect() as connection:
        row = connection.execute(
            """
            SELECT 1
            FROM sent_emails
            WHERE campaign_id = ? AND email = ?
            """,
            (campaign_id, email.lower().strip()),
        ).fetchone()

    return row is not None


def record_sent(
    campaign_id: str,
    email: str,
    name: str,
):
    with connect() as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO sent_emails
                (campaign_id, email, name)
            VALUES (?, ?, ?)
            """,
            (
                campaign_id,
                email.lower().strip(),
                name,
            ),
        )

        connection.commit()