from pydantic_settings import BaseSettings, SettingsConfigDict

from utils.logger import setup_logger


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    ENV: str = "local"
    DATABASE_URL: str
    FRONTEND_URL: str
    AXIOM_TOKEN: str = ""
    SHOW_THINKING_DETAILS: bool = False
    PROVIDER: str = "google"
    GEMINI_TEXTGEN_MODEL: str = "gemini-2.5-flash"
    GEMINI_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_TEXTGEN_MODEL: str = "google/gemini-2.5-flash"
    OPENROUTER_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_TEXTGEN_MODEL: str = "llama3"


settings = Settings()
logger = setup_logger(settings.AXIOM_TOKEN, settings.ENV)
