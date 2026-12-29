import sqlite3
import shutil
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from app.config import get_settings
from app.responses.database import connect


TEST_EMAIL = "akfpanda@icloud.com"
TEST_NAME = "Harriet Jones"


def main():
    settings = get_settings()

    if settings.sharepoint_sync_mode != "local":
        raise RuntimeError("This reset supports local mode only.")

    path = Path(settings.sharepoint_local_path)

    with connect() as db:
        records = db.execute(
            """
            SELECT response_id, name, email
            FROM settlement_responses
            WHERE lower(email) = ?
            """,
            (TEST_EMAIL,),
        ).fetchall()

    if len(records) != 1 or records[0]["name"] != TEST_NAME:
        raise RuntimeError(
            "Expected exactly one matching Harriet Jones test record."
        )

    response_id = records[0]["response_id"]

    print("Removing test record:")
    print(TEST_NAME)
    print(TEST_EMAIL)

    confirmation = input("Type RESET HARRIET: ")

    if confirmation != "RESET HARRIET":
        print("Canceled.")
        return

    backup_dir = Path("data/backups")
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    backup_path = backup_dir / f"settlement_before_reset_{timestamp}.xlsx"

    shutil.copy2(path, backup_path)

    workbook = load_workbook(path)

    for sheet_name in ("Acceptances", "Rejections"):
        sheet = workbook[sheet_name]

        for row_number in range(sheet.max_row, 1, -1):
            if str(sheet.cell(row_number, 6).value or "") == response_id:
                sheet.delete_rows(row_number)

        table_name = (
            "AcceptancesTable"
            if sheet_name == "Acceptances"
            else "RejectionsTable"
        )

        if table_name in sheet.tables:
            sheet.tables[table_name].ref = (
                f"A1:G{max(2, sheet.max_row)}"
            )

    workbook.save(path)

    verification = load_workbook(path, read_only=True)

    try:
        for sheet_name in ("Acceptances", "Rejections"):
            for row in verification[sheet_name].iter_rows(
                min_row=2,
                values_only=True,
            ):
                if str(row[5]) == response_id:
                    raise RuntimeError(
                        "Harriet's row still exists in Excel."
                    )
    finally:
        verification.close()

    with connect() as db:
        db.execute(
            "DELETE FROM sharepoint_sync WHERE response_id = ?",
            (response_id,),
        )

        db.execute(
            "DELETE FROM response_history WHERE response_id = ?",
            (response_id,),
        )

        db.execute(
            "DELETE FROM settlement_responses WHERE response_id = ?",
            (response_id,),
        )

        db.commit()

    print("Harriet's test response removed.")
    print("Alexis Foster's record preserved.")
    print(f"Workbook backup: {backup_path}")


if __name__ == "__main__":
    main()