from functools import lru_cache

from pydantic_settings import BaseSettings

DEV_JWT_SECRET = "dev-only-secret-do-not-use-in-production"
DEV_STAFF_PASSWORD = "staff12345"


class Settings(BaseSettings):
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./laf.db"

    jwt_secret: str = DEV_JWT_SECRET
    jwt_ttl_minutes: int = 12 * 60
    staff_id: str = "staff"
    staff_password: str = DEV_STAFF_PASSWORD
    staff_name: str = "Lost-and-Found Desk"
    login_max_failures: int = 5
    login_window_seconds: int = 300

    rabbitmq_url: str = ""
    events_exchange: str = "laf.events"
    relay_poll_seconds: float = 1.0
    retry_delay_ms: int = 10_000
    max_retries: int = 5
    metrics_port: int = 9100

    s3_endpoint: str = ""
    s3_public_endpoint: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_bucket: str = "laf-photos"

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

    def check_production_secrets(self) -> None:
        if self.environment != "production":
            return
        if self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < 32:
            raise RuntimeError("LAF_JWT_SECRET must be set to a random value of at least 32 characters")
        if self.staff_password == DEV_STAFF_PASSWORD:
            raise RuntimeError("LAF_STAFF_PASSWORD must be changed in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
