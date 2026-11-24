from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./laf.db"

    jwt_secret: str = "change-me-in-production-0123456789"
    jwt_ttl_minutes: int = 12 * 60
    staff_id: str = "staff"
    staff_password: str = "staff12345"
    staff_name: str = "Lost-and-Found Desk"

    rabbitmq_url: str = ""
    events_exchange: str = "laf.events"
    relay_poll_seconds: float = 1.0
    retry_delay_ms: int = 10_000
    max_retries: int = 5

    s3_endpoint: str = ""
    s3_public_endpoint: str = ""
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "laf-photos"
    s3_secure: bool = False

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = False
    mail_from: str = "FoundIt <noreply@foundit.local>"
    email_domain: str = "stu.sdu.edu.kz"
    staff_email: str = "lost-and-found@sdu.edu.kz"
    public_url: str = "http://localhost:8080"

    model_config = {"env_prefix": "LAF_"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
