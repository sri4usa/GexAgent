"""
Application settings. Loaded from environment variables or .env file.
"""
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    REDIS_URL: str = 'redis://localhost:6379/0'
    REDIS_PUBSUB_URL: str = 'redis://localhost:6379/1'
    POSTGRES_DSN: str = 'postgresql://gex:gex@localhost:5432/gex'
    SCHWAB_CLIENT_ID: str = ''
    SCHWAB_CLIENT_SECRET: str = ''
    FRED_API_KEY: str = ''
    REDIS_MAX_CONNECTIONS: int = 20
    POSTGRES_POOL_MIN: int = 2
    POSTGRES_POOL_MAX: int = 10

    class Config:
        env_file = '.env'

settings = Settings()
