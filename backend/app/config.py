from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://sparc:sparc@localhost:5432/sparc"
    redis_url: str = "redis://localhost:6379/0"
    kafka_bootstrap_servers: str = "localhost:19092"
    raw_topic: str = "sparc.upi.transactions.raw"
    alert_topic: str = "sparc.upi.alerts.high_risk"
    vpa_hash_salt: str = "local-development-salt"
    cors_origins: str = "http://localhost:5173"
    block_threshold: int = 80
    step_up_threshold: int = 55
    alert_topic_enabled: bool = True
    model_path: str = ".sparc/isolation-forest.joblib"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
