from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    app_name: str = "Mobility Decision Agent"  # Default value
    debug: bool = False  # Default value
    openai_api_key: str
    perplexity_api_key: str
    
    class Config:
        env_file = ".env"   # used only locally

@lru_cache
def get_settings():        # import anywhere without re-parsing env each time
    return Settings()

