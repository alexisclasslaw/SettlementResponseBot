from pathlib import Path
from html import escape
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import get_settings
from app.responses.tokens import create_response_token

BASE_DIR = Path(__file__).resolve().parents[2]

TEMPLATE_DIR = BASE_DIR / "templates"

SECRET_TEMPLATE_DIR = Path("/etc/secrets")

template_directories = []

if (
    SECRET_TEMPLATE_DIR
    / "settlement_email.html"
).is_file():
    template_directories.append(
        str(SECRET_TEMPLATE_DIR)
    )

template_directories.append(
    str(TEMPLATE_DIR)
)

environment = Environment(
    loader=FileSystemLoader(
        template_directories
    ),
    autoescape=select_autoescape(["html", "xml"]),
)


def build_buttons(email: str) -> str:

    settings = get_settings()

    token = create_response_token(
        email=email,
        campaign_id=settings.campaign_id,
    )

    base_url = settings.public_base_url.rstrip("/")

    response_url = (
        f"{base_url}/respond"
        f"?token={quote(token, safe='')}"
    )

    return f"""
    <div style="margin:20px 0;">

        <a href="{escape(response_url, quote=True)}"
           style="
               display:inline-block;
               padding:14px 24px;
               background-color:#174a7e;
               color:#ffffff;
               text-decoration:none;
               border-radius:5px;
               font-weight:bold;
           ">
            Respond to Settlement
        </a>

    </div>
    """
def render_settlement_email(
    name: str,
    email: str,
) -> str:

    settings = get_settings()

    template = environment.get_template(
        "settlement_email.html"
    )

    first_name = (
        name.strip().split()[0]
        if name.strip()
        else "Client"
    )

    return template.render(
        name=first_name,
        buttons=build_buttons(email),
        public_base_url=settings.public_base_url,
    )
from markupsafe import Markup

def build_interactive_buttons() -> Markup:
    return Markup("""
        <div id="settlement-response-buttons">

            <button
                type="button"
                class="settlement-button"
                data-settlement-decision="accepted"
                aria-pressed="false">
                I Accept the Settlement
            </button>

            <button
                type="button"
                class="settlement-button"
                data-settlement-decision="rejected"
                aria-pressed="false">
                I Reject the Settlement
            </button>

            <button
                type="button"
                class="settlement-button"
                id="callback-button"
                aria-expanded="false"
                aria-controls="callback-panel">
                I would like to speak to an M&amp;R attorney
                before deciding.
            </button>

            <div id="callback-panel" hidden>

                <p>
                    Please select an available date and time
                    for a 30-minute telephone callback.
                </p>

                <label for="callback-slot">
                    Available appointment:
                </label>

                <select id="callback-slot"
                        style="display:block;width:100%;
                        padding:12px;margin:10px 0;">
                    <option value="">
                        Loading available times...
                    </option>
                </select>

                <label for="callback-phone">
                    Phone number:
                </label>

                <input
                    id="callback-phone"
                    type="tel"
                    autocomplete="tel"
                    maxlength="30"
                    placeholder="Phone number"
                    style="display:block;width:100%;
                    box-sizing:border-box;
                    padding:12px;margin:10px 0;">

                <button
                    type="button"
                    id="schedule-callback"
                    class="settlement-button">
                    Schedule Telephone Callback
                </button>

                <p id="callback-status"
                   role="status"
                   aria-live="polite"></p>

            </div>

            <p id="response-status"
               role="status"
               aria-live="polite"></p>

        </div>
    """)