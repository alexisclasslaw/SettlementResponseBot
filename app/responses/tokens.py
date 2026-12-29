from itsdangerous import (
    URLSafeTimedSerializer,
    BadSignature,
    SignatureExpired,
)

from app.config import get_settings


def get_serializer():
    settings = get_settings()

    if not settings.response_token_secret:
        raise RuntimeError(
            "RESPONSE_TOKEN_SECRET is not configured."
        )

    return URLSafeTimedSerializer(
        settings.response_token_secret,
        salt="settlement-response-v1",
    )


def create_response_token(
    email: str,
    campaign_id: str,
) -> str:

    serializer = get_serializer()

    return serializer.dumps({
        "email": email.strip().lower(),
        "campaign_id": campaign_id,
    })


def verify_response_token(token: str) -> dict:

    settings = get_settings()

    serializer = get_serializer()

    try:
        data = serializer.loads(
            token,
            max_age=settings.response_token_max_age,
        )

    except SignatureExpired:
        raise ValueError("This response link has expired.")

    except BadSignature:
        raise ValueError("This response link is invalid.")

    if not isinstance(data, dict):
        raise ValueError("Invalid response information.")

    email = data.get("email")
    campaign_id = data.get("campaign_id")

    if not isinstance(email, str) or not isinstance(campaign_id, str):
        raise ValueError("Invalid response information.")

    if not email or not campaign_id:
        raise ValueError("Missing response information.")

    return {
        "email": email.strip().lower(),
        "campaign_id": campaign_id,
    }