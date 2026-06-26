from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    SERVICE_NAME: str = "Wishlists Service"
    PORT: int = 8002
    DATABASE_WISHLISTS_URL: str = ""
    USER_SERVICE_URL: str = "http://localhost:8001"

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
