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
    """
    VERSION B - Settlement email buttons.

    Changes from Version A:
    1. Narrower Outlook VML buttons.
    2. Improved callback label wrapping.
    3. Plain HTML fallback links.

    To restore Version A, use:
        git switch main
    """

    settings = get_settings()

    token = create_response_token(
        email=email,
        campaign_id=settings.campaign_id,
    )

    base_url = settings.public_base_url.rstrip("/")

    token_query = quote(token, safe="")

    buttons = [
        (
            "I Accept the Settlement",
            "Accept Settlement",
            f"{base_url}/respond?token={token_query}&intent=accept",
        ),
        (
            "I Reject the Settlement",
            "Reject Settlement",
            f"{base_url}/respond?token={token_query}&intent=reject",
        ),
        (
            "I would like to speak to an M&R attorney before deciding.",
            "Schedule Attorney Callback",
            f"{base_url}/respond?token={token_query}&intent=callback",
        ),
    ]

    button_rows = []
    fallback_rows = []

    for index, (label, short_label, url) in enumerate(buttons):

        safe_url = escape(url, quote=True)
        safe_label = escape(label)
        safe_short_label = escape(short_label)

        # VERSION B:
        # Narrower than Version A's 500px VML buttons.
        vml_width = 420

        # Extra height for the longer callback label.
        vml_height = 88 if index == 2 else 54

        button_rows.append(f"""
        <tr>
            <td
                align="center"
                style="
                    padding:0 0 14px 0;
                ">

                <table
                    role="presentation"
                    border="0"
                    cellpadding="0"
                    cellspacing="0"
                    width="100%"
                    style="
                        width:100%;
                        border-collapse:separate;
                    ">

                    <tr>
                        <td
                            align="center"
                            valign="middle"
                            bgcolor="#174a7e"
                            style="
                                background-color:#174a7e;
                                border-radius:5px;
                                text-align:center;
                            ">

                            <!--[if mso]>
                            <v:roundrect
                                xmlns:v="urn:schemas-microsoft-com:vml"
                                xmlns:w="urn:schemas-microsoft-com:office:word"
                                href="{safe_url}"
                                style="
                                    height:{vml_height}px;
                                    v-text-anchor:middle;
                                    width:{vml_width}px;
                                "
                                arcsize="8%"
                                stroke="f"
                                fillcolor="#174a7e">

                                <w:anchorlock/>

                                <v:textbox
                                    inset="18px,6px,18px,6px">

                                    <center
                                        style="
                                            color:#ffffff;
                                            font-family:Arial,Helvetica,sans-serif;
                                            font-size:16px;
                                            font-weight:bold;
                                            line-height:22px;
                                        ">
                                        {safe_label}
                                    </center>

                                </v:textbox>

                            </v:roundrect>
                            <![endif]-->

                            <!--[if !mso]><!-->
                            <a
                                href="{safe_url}"
                                target="_blank"
                                style="
                                    display:block;
                                    background-color:#174a7e;
                                    color:#ffffff;
                                    font-family:Arial,Helvetica,sans-serif;
                                    font-size:16px;
                                    font-weight:bold;
                                    line-height:24px;
                                    text-align:center;
                                    text-decoration:none;
                                    padding:16px 18px;
                                    border-radius:5px;
                                    -webkit-text-size-adjust:none;
                                    overflow-wrap:break-word;
                                ">

                                <span style="color:#ffffff;">
                                    {safe_label}
                                </span>

                            </a>
                            <!--<![endif]-->

                        </td>
                    </tr>

                </table>

            </td>
        </tr>
        """)

        fallback_rows.append(f"""
        <tr>
            <td
                style="
                    padding:5px 0;
                    font-family:Arial,Helvetica,sans-serif;
                    font-size:14px;
                    line-height:20px;
                ">

                <a
                    href="{safe_url}"
                    target="_blank"
                    style="
                        color:#174a7e;
                        text-decoration:underline;
                    ">
                    {safe_short_label}
                </a>

            </td>
        </tr>
        """)

    return f"""
    <!-- VERSION B: Outlook-compatible settlement buttons -->

    <table
        role="presentation"
        border="0"
        cellpadding="0"
        cellspacing="0"
        width="100%"
        style="
            width:100%;
            border-collapse:separate;
            margin:20px 0;
        ">

        {''.join(button_rows)}

    </table>

    <!-- VERSION B: Fallback links -->

    <table
        role="presentation"
        border="0"
        cellpadding="0"
        cellspacing="0"
        width="100%"
        style="
            width:100%;
            margin-top:12px;
        ">

        <tr>
            <td
                style="
                    padding:10px 0;
                    font-family:Arial,Helvetica,sans-serif;
                    font-size:13px;
                    color:#555555;
                ">

                If the buttons above do not display correctly,
                please use the links below:

            </td>
        </tr>

        {''.join(fallback_rows)}

    </table>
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