from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(
        default="postgresql+asyncpg://logisflow:logisflow@localhost:5432/logisflow",
        alias="DATABASE_URL",
    )
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL")
    gmail_credentials_path: Path = Field(
        default=Path("./credentials.json"),
        alias="GMAIL_CREDENTIALS_PATH",
    )
    gmail_token_path: Path = Field(default=Path("./token.json"), alias="GMAIL_TOKEN_PATH")
    gmail_query: str = Field(default="is:unread in:inbox", alias="GMAIL_QUERY")
    gmail_label: str = Field(default="", alias="GMAIL_LABEL")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    def build_gmail_query(self) -> str:
        if self.gmail_label.strip():
            label = self.gmail_label.strip()
            if not label.startswith("label:"):
                label = f"label:{label}"
            return f"{label} is:unread"
        return self.gmail_query


def get_settings() -> Settings:
    return Settings()
