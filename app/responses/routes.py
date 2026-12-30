from html import escape
from fastapi import Request
from html import escape
from fastapi.responses import JSONResponse
from app.scheduling.availability import get_available_slots
from app.responses.database import connect
from app.email.templates import render_settlement_email
from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.responses import RedirectResponse
from app.responses.database import connect
from app.config import get_settings
from app.email.csv_loader import load_clients_csv
from app.responses.tokens import verify_response_token
from app.responses.database import record_response
from app.responses.sharepoint_list import sync_decision_to_list
from app.scheduling.calendar import notify_attorney_of_booking
from pydantic import BaseModel
from fastapi import HTTPException

from app.scheduling.calendar import book_callback
from fastapi.templating import Jinja2Templates
from app.email.templates import (
    environment,
    build_interactive_buttons,
)
router = APIRouter(prefix="/respond")
class CallbackRequest(BaseModel):
    token: str
    start: str
    phone: str

@router.post("/callback/book")
def schedule_callback(request: CallbackRequest):

    data, client = get_response_data(
        request.token,
        "accept",
    )

    try:
        booking = book_callback(
            client_name=client.name,
            client_email=str(client.email),
            phone=request.phone,
            start_iso=request.start,
            campaign_id=data["campaign_id"],
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    # The calendar appointment has been created.
    # Now notify the attorney.
    try:
        notify_attorney_of_booking(
            client_name=client.name,
            client_email=str(client.email),
            phone=request.phone,
            start_iso=booking["start"],
            event_id=booking["event_id"],
        )

    except Exception:
        import logging

        logging.getLogger(__name__).exception(
            "Callback booked, but attorney notification failed. "
            "Booking ID: %s",
            booking["booking_id"],
        )

    return JSONResponse({
        "success": True,
        "message": "Your telephone callback has been scheduled.",
        "start": booking["start"],
    })
@router.get("", response_class=HTMLResponse)
def unified_response_page(
    request: Request,
    token: str,
    intent: str = "",
):
    if intent not in {"", "accept", "reject", "callback"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid response action.",
        )

    # Validate the signed token and client.
    get_response_data(token, "accept")

    if intent in {"accept", "reject"}:
        label = (
            "Acceptance"
            if intent == "accept"
            else "Rejection"
        )

        safe_token = escape(token, quote=True)

        html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">

    <title>Settlement __LABEL__</title>

    <style>
        body {
            font-family: Arial, sans-serif;
            background: #f4f6f8;
            margin: 0;
            padding: 24px;
        }

        .card {
            max-width: 520px;
            margin: 70px auto;
            background: white;
            padding: 32px;
            border-radius: 8px;
            box-shadow: 0 3px 12px rgba(0,0,0,.08);
            text-align: center;
        }

        button {
            background: #174a7e;
            color: white;
            border: none;
            padding: 15px 25px;
            border-radius: 5px;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
        }

        button:disabled {
            background: #74818c;
            cursor: default;
        }

        #status {
            margin-top: 20px;
            font-weight: bold;
        }
    </style>
</head>

<body>
    <div class="card">
        <h2>Settlement __LABEL__</h2>

        <p>
            Please confirm your settlement
            __LABEL_LOWER__.
        </p>

        <form id="decision-form">
            <input
                type="hidden"
                name="token"
                value="__TOKEN__"
            >

            <button type="submit" id="confirm-button">
                Confirm __LABEL__
            </button>
        </form>

        <p id="status" role="status"></p>
    </div>

    <script>
        const form = document.getElementById("decision-form");
        const button = document.getElementById("confirm-button");
        const status = document.getElementById("status");

        form.addEventListener("submit", async (event) => {
            event.preventDefault();

            button.disabled = true;
            status.textContent = "Recording your selection...";

            try {
                const response = await fetch(
                    "/respond/__INTENT__",
                    {
                        method: "POST",
                        body: new FormData(form)
                    }
                );

                if (!response.ok) {
                    throw new Error("Unable to record selection");
                }

                status.textContent =
                    "Your selection has been recorded.";

                button.style.display = "none";

            } catch (error) {
                status.textContent =
                    "Unable to record your selection. Please try again.";

                button.disabled = false;
            }
        });
    </script>
</body>
</html>
        """

        html = (
            html.replace("__LABEL__", label)
            .replace("__LABEL_LOWER__", label.lower())
            .replace("__TOKEN__", safe_token)
            .replace("__INTENT__", intent)
        )

        return HTMLResponse(html)

    # Callback opens the existing interactive settlement page.
        # Display the standalone telephone callback scheduler.

    # Preserve the original unified response page
    # for links without an intent parameter.
    if intent == "callback":
        return page_templates.TemplateResponse(
            request=request,
            name="callback_page.html",
            context={
                "token": token,
            },
        )

    return response_page(
        request=request,
        decision="accept",
        token=token,
        intent=intent,
    )
page_templates = Jinja2Templates(directory="templates")

def find_client(email: str):

    settings = get_settings()

    result = load_clients_csv(
        settings.clients_csv_path
    )

    if result.errors:
        raise RuntimeError(
            "Client CSV contains validation errors."
        )

    matches = [
        client
        for client in result.clients
        if str(client.email).lower() == email.lower()
    ]

    if len(matches) != 1:
        raise HTTPException(
            status_code=404,
            detail="Client record not found.",
        )

    return matches[0]


def get_response_data(token: str, decision: str):

    if decision not in {"accept", "reject"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid decision.",
        )

    try:
        data = verify_response_token(token)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired response link.",
        )

        # The token has already been verified cryptographically.
    # Preserve its original campaign ID instead of comparing
    # it with the currently active sending campaign.

    campaign_id = data.get("campaign_id")

    if (
        not isinstance(campaign_id, str)
        or not campaign_id.strip()
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid campaign information.",
        )


    client = find_client(data["email"])

    return data, client
@router.get("/callback/availability")
def callback_availability(token: str):

    data, client = get_response_data(
        token,
        "accept",
    )

    slots = get_available_slots()

    return JSONResponse({
        "success": True,
        "duration_minutes": 30,
        "timezone": "America/New_York",
        "slots": slots,
    })
@router.get("/{decision}", response_class=HTMLResponse)
def response_page(
    request: Request,
    decision: str,
    token: str,
    intent: str = "",
):
    data, client = get_response_data(token, decision)

    with connect() as db:
        existing = db.execute(
            """
            SELECT decision
            FROM settlement_responses
            WHERE campaign_id = ?
              AND email = ?
            """,
            (
                data["campaign_id"],
                data["email"],
            ),
        ).fetchone()

        # Always display both buttons as unselected
    # when the response page first opens.
    current = ""

    template = environment.get_template(
        "settlement_email.html"
    )

    first_name = (
        client.name.strip().split()[0]
        if client.name.strip()
        else "Client"
    )

    email_content = template.render(
        name=first_name,
        buttons=build_interactive_buttons(),
    )

    return page_templates.TemplateResponse(
        request=request,
        name="response_page.html",
        context={
            "email_content": email_content,
            "token": token,
            "current_decision": current,
            "intent": intent,
        },
    )
@router.post("/{decision}")
def submit_response(
    decision: str,
    token: str = Form(...),
):
    data, client = get_response_data(token, decision)

    normalized_decision = (
        "accepted"
        if decision == "accept"
        else "rejected"
    )

    result = record_response(
        campaign_id=data["campaign_id"],
        email=str(client.email),
        name=client.name,
        decision=normalized_decision,
    )
        # Retrieve the current saved response.
    with connect() as db:
        saved = db.execute(
            """
            SELECT *
            FROM settlement_responses
            WHERE campaign_id = ?
              AND email = ?
            """,
            (
                data["campaign_id"],
                data["email"],
            ),
        ).fetchone()

    if saved is None:
        raise RuntimeError(
            "Settlement response was not saved."
        )

    # Synchronize the current decision to SharePoint.
    sync_decision_to_list(
        response_id=saved["response_id"],
        campaign_id=saved["campaign_id"],
        email=saved["email"],
        name=saved["name"],
        decision=saved["decision"],
        submitted_at=saved["submitted_at"],
    )

    return JSONResponse({
        "success": True,
        "decision": normalized_decision,
        "result": result,
    })
