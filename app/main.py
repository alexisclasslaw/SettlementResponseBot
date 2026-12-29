from fastapi import FastAPI

from app.config import get_settings
from app.responses.routes import router as response_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Settlement communication and response management.",
)

app.include_router(response_router)


@app.get("/")
def home():
    return {
        "application": settings.app_name,
        "environment": settings.app_env,
        "status": "running",
        "email_sending_enabled": settings.enable_email_sending,
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "application": settings.app_name,
    }