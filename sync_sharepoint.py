from app.config import get_settings
from app.responses.sharepoint import (
    get_pending_responses,
    sync_sharepoint,
)


def main():

    settings = get_settings()

    pending = get_pending_responses()

    print("\nSHAREPOINT SYNCHRONIZATION")
    print("=" * 50)

    print(f"Sync mode: {settings.sharepoint_sync_mode}")
    print(f"Pending responses: {len(pending)}")

    if settings.sharepoint_sync_mode == "local":
        print(
            "Local mode: reconciling all SQLite records "
            "against the workbook."
        )

    elif not pending:
        print("Nothing to synchronize.")
        return

    confirmation = input(
        "\nType SYNC to update SharePoint: "
    )

    if confirmation != "SYNC":
        print("Canceled.")
        return

    changes = sync_sharepoint()

    print("\nSynchronization complete.")
    print(f"Workbook changes: {changes}")


if __name__ == "__main__":
    main()