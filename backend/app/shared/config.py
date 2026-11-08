from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # SQLite keeps the prototype runnable with zero setup.
    # Production target from ADR-001: postgresql+psycopg://user:pass@host/laf
    database_url: str = "sqlite:///./laf.db"

    model_config = {"env_prefix": "LAF_"}
