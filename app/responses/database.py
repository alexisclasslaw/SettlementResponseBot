import sqlite3
import uuid
import os
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings


def connect():
    settings = get_settings()

    path = Path(
        os.getenv(
            "SETTLEMENT_DB_PATH",
            settings.response_database_path,
        )
    )

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        path,
        timeout=30,
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS settlement_responses (
            response_id TEXT PRIMARY KEY,
            campaign_id TEXT NOT NULL,
            email TEXT NOT NULL,
            name TEXT NOT NULL,
            decision TEXT NOT NULL,
            submitted_at TEXT NOT NULL,

            UNIQUE(campaign_id, email)
        )
        """
    )

        # Initialize SharePoint synchronization tracking.
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS sharepoint_sync (
            response_id TEXT PRIMARY KEY
        )
        """
    )

    connection.commit()

    return connection


def record_response(
    campaign_id: str,
    email: str,
    name: str,
    decision: str,
):
    if decision not in {"accepted", "rejected"}:
        raise ValueError("Invalid settlement decision.")

    email = email.strip().lower()

    submitted_at = datetime.now(
        timezone.utc
    ).isoformat()

    with connect() as db:

        # Preserve every decision change for auditing.
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS response_history (
                history_id TEXT PRIMARY KEY,
                response_id TEXT NOT NULL,
                campaign_id TEXT NOT NULL,
                email TEXT NOT NULL,
                previous_decision TEXT,
                new_decision TEXT NOT NULL,
                changed_at TEXT NOT NULL
            )
            """
        )

        existing = db.execute(
            """
            SELECT *
            FROM settlement_responses
            WHERE campaign_id = ?
              AND email = ?
            """,
            (campaign_id, email),
        ).fetchone()

        if existing:

            if existing["decision"] == decision:
                return "already_recorded"

            response_id = existing["response_id"]
            previous_decision = existing["decision"]

            db.execute(
                """
                UPDATE settlement_responses
                SET decision = ?,
                    submitted_at = ?,
                    name = ?
                WHERE response_id = ?
                """,
                (
                    decision,
                    submitted_at,
                    name,
                    response_id,
                ),
            )

            result = "updated"

        else:

            response_id = str(uuid.uuid4())
            previous_decision = None

            db.execute(
                """
                INSERT INTO settlement_responses (
                    response_id,
                    campaign_id,
                    email,
                    name,
                    decision,
                    submitted_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    response_id,
                    campaign_id,
                    email,
                    name,
                    decision,
                    submitted_at,
                ),
            )

            result = "recorded"

        db.execute(
            """
            INSERT INTO response_history (
                history_id,
                response_id,
                campaign_id,
                email,
                previous_decision,
                new_decision,
                changed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                response_id,
                campaign_id,
                email,
                previous_decision,
                decision,
                submitted_at,
            ),
        )

        # A changed decision must be synchronized again.
        db.execute(
            """
            DELETE FROM sharepoint_sync
            WHERE response_id = ?
            """,
            (response_id,),
        )

        db.commit()

    return result