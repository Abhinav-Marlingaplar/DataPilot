import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "dev-insecure-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://datapilot:datapilot@localhost:5440/datapilot"
    jwt_secret: str = INSECURE_DEFAULT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    data_dir: str = "./data"
    max_upload_mb: int = 5
    max_rows: int = 200_000
    max_columns: int = 100
    max_datasets_per_user: int = 20

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    send_sample_values: bool = False

    job_max_attempts: int = 3
    job_stale_seconds: int = 60

    @property
    def demo_mode(self) -> bool:
        return not self.groq_api_key.strip()


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.jwt_secret == INSECURE_DEFAULT_SECRET:
        logging.getLogger("datapilot").warning(
            "JWT_SECRET is the insecure development default. Set a real secret in .env."
        )
    return s
