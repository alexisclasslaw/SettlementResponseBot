from app.config import get_settings
from app.scheduling.availability import get_available_slots


def main():

    settings = get_settings()

    if not settings.attorney_calendar_email:
        raise RuntimeError(
            "ATTORNEY_CALENDAR_EMAIL is missing."
        )

    print("\nATTORNEY CALENDAR TEST")
    print("=" * 50)

    print("Duration:", settings.callback_duration_minutes)
    print("Timezone:", settings.callback_timezone)

    print("\nRetrieving availability...\n")

    slots = get_available_slots()

    print("Available slots:", len(slots))

    print("\nFirst 20 available appointments:")

    for slot in slots[:40]:
        print(slot["start"])

    print("\nNo appointments were created.")


if __name__ == "__main__":
    main()