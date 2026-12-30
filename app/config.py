from functools import lru_cache
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SettlementResponseBot"
    app_env: str = "development"

    enable_email_sending: bool = False
    test_mode: bool = True
    test_email: str = ""

    # Production safeguards
    settlement_buttons_live: bool = False
    campaign_id: str = "settlement-001"
    production_batch_limit: int = 100
    email_delay_seconds: float = 3.0

    microsoft_tenant_id: str = ""
    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    microsoft_sender_email: str = "info@classlawdc.com"

    public_base_url: str = "http://127.0.0.1:8000"

    settlement_email_subject: str = "Tesla Full Self Driving Settlement Communication - Response Requested"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Settlement response security
    response_token_secret: str = ""
    response_token_max_age: int = 2592000

    # Local response database
    response_database_path: str = "data/settlement_responses.sqlite3"
    # SharePoint synchronization
    sharepoint_sync_mode: str = "local"

    sharepoint_local_path: str = (
        r"C:\Users\alexisfoster"
        r"\Migliaccio Law Firm PLLC"
        r"\M&R LLP - M&R LLP"
        r"\Tesla HW3 FSD"
        r"\Settlement_Responses.xlsx"
    )

    sharepoint_drive_id: str = ""
    sharepoint_item_id: str = ""
    # SharePoint List integration
    sharepoint_site_id: str = ""
    sharepoint_list_id: str = ""

    # Attorney callback scheduling
    attorney_calendar_email: str = ""

    callback_duration_minutes: int = 30

    callback_timezone: str = "America/New_York"

    callback_start_hour: int = 9
    callback_end_hour: int = 17

    callback_days_ahead: int = 30
    callback_notification_cc_email: str = ""
    # Safety switch
    enable_calendar_booking: bool = False
    clients_csv_path: str = "data/clients.csv"
    # Copy the designated paralegal on settlement emails.
    settlement_cc_email: str = ""

@lru_cache
def get_settings() -> Settings:
    return Settings()