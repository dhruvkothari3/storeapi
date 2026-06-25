from functools import lru_cache
from typing import Optional

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class BaseConfig(BaseSettings):
    ENV_state: Optional[str] = "dev"

    model_config = ConfigDict(
        env_file=".env",
        extra="ignore",  # ✅ THIS FIXES THE ERROR
    )


class GlobalConfig(BaseSettings):
    DATABASE_URL: Optional[str] = None
    DB_FORCE_ROLLBACK: bool = False
    

    model_config = ConfigDict(
        env_file=".env",
        extra="ignore",
    )


class DevConfig(GlobalConfig):
    model_config = {"env_prefix": "DEV_"}


class ProdConfig(GlobalConfig):
    model_config = {"env_prefix": "PROD_"}


class TestConfig(GlobalConfig):
    model_config = {"env_prefix": "TEST_"}
    DATABASE_URL: str = "sqlite:///./test.db"
    DB_FORCE_ROLLBACK: bool = True


@lru_cache()
def get_config(env_state: str):
    configs = {"dev": DevConfig, "prod": ProdConfig, "test": TestConfig}
    return configs[env_state]()


config = get_config(BaseConfig().ENV_state)
print("ENV =", BaseConfig().ENV_state)
print("DB URL =", config.DATABASE_URL)
