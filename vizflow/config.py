from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str = f"sqlite:///{ROOT / 'data' / 'vizflow.db'}"
    demo_database_url: str = f"sqlite:///{ROOT / 'data' / 'vizflow-demo.db'}"
    vizflow_reports_dir: Path = ROOT / 'data' / 'reports'
    vizflow_provider: str = "deterministic"
    vizflow_timezone: str = "Asia/Kolkata"
    vizflow_plant_day_hour: int = 0
    vizflow_worker_poll_seconds: float = 1.0
    vizflow_max_retries: int = 2
    timesfm_checkpoint: str | None = None
    vizflow_model_checkpoint: str | None = None
    vizflow_model_allow_download: bool = False
    vizflow_ai_backend: str = 'auto'
    vizflow_ai_device: str = 'auto'


@lru_cache
def get_settings() -> Settings:
    return Settings()
