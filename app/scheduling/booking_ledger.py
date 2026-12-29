import sqlite3
import uuid

from app.responses.database import connect


def initialize_booking_table():

    with connect() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS callback_bookings (
                booking_id TEXT PRIMARY KEY,
                campaign_id TEXT NOT NULL,
                email TEXT NOT NULL,
                client_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                calendar_event_id TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                UNIQUE(campaign_id, email)
            )
            """
        )

        db.commit()


def get_existing_booking(campaign_id, email):

    initialize_booking_table()

    with connect() as db:
        row = db.execute(
            """
            SELECT *
            FROM callback_bookings
            WHERE campaign_id = ?
              AND email = ?
            """,
            (campaign_id, email.lower().strip()),
        ).fetchone()

    return dict(row) if row else None


def reserve_booking(
    campaign_id,
    email,
    client_name,
    phone,
    start_time,
    end_time,
):

    initialize_booking_table()

    booking_id = str(uuid.uuid4())

    with connect() as db:

        db.execute("BEGIN IMMEDIATE")

        existing = db.execute(
            """
            SELECT booking_id
            FROM callback_bookings
            WHERE campaign_id = ?
              AND email = ?
            """,
            (campaign_id, email.lower().strip()),
        ).fetchone()

        if existing:
            return None

        db.execute(
            """
            INSERT INTO callback_bookings (
                booking_id,
                campaign_id,
                email,
                client_name,
                phone,
                start_time,
                end_time,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                booking_id,
                campaign_id,
                email.lower().strip(),
                client_name,
                phone,
                start_time,
                end_time,
            ),
        )

        db.commit()

    return booking_id


def mark_booking_complete(booking_id, event_id):

    with connect() as db:

        db.execute(
            """
            UPDATE callback_bookings
            SET calendar_event_id = ?,
                status = 'scheduled'
            WHERE booking_id = ?
            """,
            (event_id, booking_id),
        )

        db.commit()