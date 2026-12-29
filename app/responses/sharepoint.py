import io
import os
import sqlite3
import tempfile

from pathlib import Path

import httpx
from openpyxl import load_workbook

from app.config import get_settings
from app.microsoft.auth import get_access_token
from app.responses.database import connect


HEADERS = [
    "Client Name",
    "Email",
    "Decision",
    "Submitted At (UTC)",
    "Campaign ID",
    "Response ID",
    "Source",
]


def get_pending_responses():
    """
    Retrieve recorded responses that have not yet
    been successfully synchronized.
    """

    with connect() as db:

        db.execute(
            """
            CREATE TABLE IF NOT EXISTS sharepoint_sync (
                response_id TEXT PRIMARY KEY,
                synced_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        db.commit()

        rows = db.execute(
            """
            SELECT
                r.response_id,
                r.campaign_id,
                r.email,
                r.name,
                r.decision,
                r.submitted_at

            FROM settlement_responses r

            LEFT JOIN sharepoint_sync s
                ON r.response_id = s.response_id

            WHERE s.response_id IS NULL

            ORDER BY r.submitted_at ASC
            """
        ).fetchall()

    return [dict(row) for row in rows]


def mark_synced(response_ids):

    if not response_ids:
        return

    with connect() as db:

        db.executemany(
            """
            INSERT OR IGNORE INTO sharepoint_sync (
                response_id
            )
            VALUES (?)
            """,
            [(response_id,) for response_id in response_ids],
        )

        db.commit()


def get_sheet_name(decision):

    if decision == "accepted":
        return "Acceptances"

    if decision == "rejected":
        return "Rejections"

    raise ValueError(
        f"Unsupported decision: {decision}"
    )


def get_existing_response_ids(workbook):

    existing = set()

    for sheet_name in ("Acceptances", "Rejections"):

        if sheet_name not in workbook.sheetnames:
            raise RuntimeError(
                f"Missing worksheet: {sheet_name}"
            )

        sheet = workbook[sheet_name]

        actual_headers = [
            sheet.cell(1, column).value
            for column in range(1, 8)
        ]

        if actual_headers != HEADERS:
            raise RuntimeError(
                f"Unexpected headers in {sheet_name}."
            )

        for row in sheet.iter_rows(
            min_row=2,
            values_only=True,
        ):

            response_id = row[5]

            if response_id:
                existing.add(str(response_id))

    return existing


def update_workbook(workbook, responses):

    existing_ids = get_existing_response_ids(workbook)

    processed_ids = []
    added = 0

    for response in responses:

        response_id = response["response_id"]

        if response_id in existing_ids:
            processed_ids.append(response_id)
            continue

        sheet_name = get_sheet_name(
            response["decision"]
        )

        sheet = workbook[sheet_name]

        row_values = [
            response["name"],
            response["email"],
            response["decision"],
            response["submitted_at"],
            response["campaign_id"],
            response_id,
            "SettlementResponseBot",
        ]

        # Reuse the initially blank template row.
        if (
            sheet.max_row == 2
            and all(
                sheet.cell(2, col).value is None
                for col in range(1, 8)
            )
        ):
            for col, value in enumerate(
                row_values,
                start=1,
            ):
                sheet.cell(2, col).value = value

        else:
            sheet.append(row_values)

        # Expand the Excel table to include the new row.
        table_name = (
            "AcceptancesTable"
            if sheet_name == "Acceptances"
            else "RejectionsTable"
        )

        if table_name in sheet.tables:
            sheet.tables[table_name].ref = (
                f"A1:G{sheet.max_row}"
            )

        existing_ids.add(response_id)
        processed_ids.append(response_id)
        added += 1

    return processed_ids, added

def reconcile_workbook(workbook):

    """
    Make both worksheets reflect the current
    settlement decisions stored in SQLite.

    Preserve existing response IDs and avoid duplicates.
    """

    with connect() as db:
        responses = [
            dict(row)
            for row in db.execute(
                """
                SELECT *
                FROM settlement_responses
                ORDER BY submitted_at
                """
            ).fetchall()
        ]

    for sheet_name in ("Acceptances", "Rejections"):

        sheet = workbook[sheet_name]

        # Preserve the existing header row.
        if sheet.max_row > 1:
            sheet.delete_rows(
                2,
                sheet.max_row - 1,
            )

    for response in responses:

        sheet_name = get_sheet_name(
            response["decision"]
        )

        sheet = workbook[sheet_name]

        sheet.append([
            response["name"],
            response["email"],
            response["decision"],
            response["submitted_at"],
            response["campaign_id"],
            response["response_id"],
            "SettlementResponseBot",
        ])

    for sheet_name, table_name in [
        ("Acceptances", "AcceptancesTable"),
        ("Rejections", "RejectionsTable"),
    ]:

        sheet = workbook[sheet_name]

        if table_name in sheet.tables:
            sheet.tables[table_name].ref = (
                f"A1:G{max(2, sheet.max_row)}"
            )

    return len(responses)
def reconcile_workbook(workbook):
    """
    Synchronize current SQLite decisions into Excel.

    - Preserve existing records.
    - Add missing records.
    - Update changed decisions.
    - Prevent duplicates.
    """

    with connect() as db:
        responses = [
            dict(row)
            for row in db.execute(
                """
                SELECT *
                FROM settlement_responses
                ORDER BY submitted_at
                """
            ).fetchall()
        ]

    # Index current responses by response ID.
    current = {
        response["response_id"]: response
        for response in responses
    }

    changes = 0

    for sheet_name in ("Acceptances", "Rejections"):

        sheet = workbook[sheet_name]

        # Work backwards so rows can be safely removed.
        for row_number in range(
            sheet.max_row,
            1,
            -1,
        ):

            response_id = sheet.cell(
                row_number,
                6,
            ).value

            if not response_id:
                continue

            response_id = str(response_id)

            response = current.get(response_id)

            if not response:
                # Preserve records not present in SQLite.
                continue

            correct_sheet = get_sheet_name(
                response["decision"]
            )

            if sheet_name != correct_sheet:
                sheet.delete_rows(row_number)
                changes += 1

    # Find all existing response IDs.
    existing_ids = get_existing_response_ids(
        workbook
    )

    for response in responses:

        response_id = response["response_id"]

        if response_id in existing_ids:
            continue

        sheet_name = get_sheet_name(
            response["decision"]
        )

        sheet = workbook[sheet_name]

        sheet.append([
            response["name"],
            response["email"],
            response["decision"],
            response["submitted_at"],
            response["campaign_id"],
            response_id,
            "SettlementResponseBot",
        ])

        existing_ids.add(response_id)

        changes += 1

    # Keep Excel table ranges accurate.
    for sheet_name, table_name in [
        ("Acceptances", "AcceptancesTable"),
        ("Rejections", "RejectionsTable"),
    ]:

        sheet = workbook[sheet_name]

        if table_name in sheet.tables:
            sheet.tables[table_name].ref = (
                f"A1:G{max(2, sheet.max_row)}"
            )

    return changes
def sync_local(responses):

    settings = get_settings()

    path = Path(settings.sharepoint_local_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"SharePoint workbook not found: {path}"
        )

    workbook = load_workbook(path)

    changes = reconcile_workbook(workbook)

    if changes:

        # Reuse the direct-save approach that
        # successfully saved the original Alexis row.
        workbook.save(path)

    # Verify that every SQLite response appears
    # in the correct worksheet.
    verification = load_workbook(
        path,
        read_only=True,
    )

    try:

        with connect() as db:
            expected = [
                dict(row)
                for row in db.execute(
                    """
                    SELECT response_id, decision
                    FROM settlement_responses
                    """
                ).fetchall()
            ]

        for response in expected:

            sheet_name = get_sheet_name(
                response["decision"]
            )

            sheet = verification[sheet_name]

            found = False

            for row in sheet.iter_rows(
                min_row=2,
                values_only=True,
            ):

                if str(row[5]) == response["response_id"]:
                    found = True
                    break

            if not found:
                raise RuntimeError(
                    "Workbook verification failed for "
                    f"{response['response_id']}"
                )

    finally:
        verification.close()

    mark_synced([
        response["response_id"]
        for response in expected
    ])

    return changes
def graph_request(method, url, **kwargs):

    token = get_access_token()

    with httpx.Client(timeout=60.0) as client:

        response = client.request(
            method,
            url,
            headers={
                "Authorization": f"Bearer {token}",
                **kwargs.pop("headers", {}),
            },
            **kwargs,
        )

    response.raise_for_status()

    return response


def sync_graph(responses):

    settings = get_settings()

    if not settings.sharepoint_drive_id:
        raise RuntimeError(
            "SHAREPOINT_DRIVE_ID is missing."
        )

    if not settings.sharepoint_item_id:
        raise RuntimeError(
            "SHAREPOINT_ITEM_ID is missing."
        )

    base_url = (
        "https://graph.microsoft.com/v1.0"
        f"/drives/{settings.sharepoint_drive_id}"
        f"/items/{settings.sharepoint_item_id}"
    )

    # Retrieve current file metadata and version.
    metadata = graph_request(
        "GET",
        base_url,
    ).json()

    etag = metadata.get("eTag")

    if not etag:
        raise RuntimeError(
            "SharePoint did not return an ETag."
        )

    # Download the current workbook.
    response = graph_request(
        "GET",
        f"{base_url}/content",
    )

    workbook_bytes = io.BytesIO(
        response.content
    )

    workbook = load_workbook(workbook_bytes)

    processed_ids, added = update_workbook(
        workbook,
        responses,
    )

    if not added:
        mark_synced(processed_ids)
        return 0

    output = io.BytesIO()

    workbook.save(output)

    output.seek(0)

    # Conditional upload prevents overwriting a file
    # that changed since we downloaded it.
    graph_request(
        "PUT",
        f"{base_url}/content",
        headers={
            "Content-Type": (
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            "If-Match": etag,
        },
        content=output.getvalue(),
    )

    mark_synced(processed_ids)

    return added


def sync_sharepoint():

    settings = get_settings()

    responses = get_pending_responses()

    # Local mode reconciles the full workbook, even when
    # SQLite previously marked responses as synchronized.
    if settings.sharepoint_sync_mode != "local":
        if not responses:
            return 0

    if settings.sharepoint_sync_mode == "local":
        return sync_local(responses)

    if settings.sharepoint_sync_mode == "graph":
        return sync_graph(responses)

    raise RuntimeError(
        "SHAREPOINT_SYNC_MODE must be local or graph."
    )