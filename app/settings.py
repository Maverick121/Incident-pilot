from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Incident Commander Pilot"
    database_url: str = "sqlite:////data/incidents.db"

    command_mode: str = "slack"

    slack_mode: str = "mock"
    slack_bot_token: str = ""
    slack_app_token: str = ""
    slack_signing_secret: str = ""
    slack_default_private_channel: bool = False

    zoom_mode: str = "mock"
    zoom_account_id: str = ""
    zoom_client_id: str = ""
    zoom_client_secret: str = ""

    auto_rca: bool = False
    postmortem_enabled: bool = True

    rca_mode: str = "mock"
    rca_service_url: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
    )


settings = Settings()