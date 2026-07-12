from typing import Optional

from fastapi.security import OAuth2PasswordBearer
from pydantic_settings import BaseSettings, SettingsConfigDict

from utils.logger import setup_logger


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    ENV: str = "local"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 30
    DATABASE_URL: str
    FRONTEND_URL: str
    AUTH_SECRET_KEY: str
    GGG_ACCOUNT_NAME: Optional[str] = None
    GGG_POESESSID: Optional[str] = None
    GOOGLE_CLIENT_ID: str
    AXIOM_TOKEN: str
    CDP_URL: str
    SHOW_THINKING_DETAILS: bool
    PROVIDER: str
    GEMINI_TEXTGEN_MODEL: str
    GEMINI_IMAGEGEN_MODEL: str
    GEMINI_API_KEY: str
    OPENROUTER_BASE_URL: str
    OPENROUTER_TEXTGEN_MODEL: str
    OPENROUTER_API_KEY: str
    OLLAMA_BASE_URL: str
    OLLAMA_TEXTGEN_MODEL: str


settings = Settings()
oauth2_scheme_guest = OAuth2PasswordBearer(tokenUrl="/user/login")
logger = setup_logger(settings.AXIOM_TOKEN, settings.ENV)
