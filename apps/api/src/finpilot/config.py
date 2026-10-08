"""Environment-backed API configuration."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the API."""

    model_config = SettingsConfigDict(case_sensitive=False, extra="ignore")

    database_url: str = "postgresql+psycopg:///finpilot"
    frontend_origin: str = "http://localhost:3000"
    session_cookie_name: str = "__Host-finpilot_session"
    session_ttl_seconds: int = 43_200
    cookie_secure: bool = True
