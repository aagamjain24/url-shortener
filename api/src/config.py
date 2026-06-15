from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://usr:pwd@localhost:5432/urlshortener"
    redis_url: str = "redis://localhost:6379/0"
    kafka_bootstrap_servers: str = "localhost:9092"
    rate_limit_per_minute: int = 100

    class Config:
        env_file = ".env"


settings = Settings()
