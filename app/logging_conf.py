import logging
from logging.config import dictConfig

from app.config import DevConfig, config


def obfuscated(email: str, obfuscated_length: int = 3) -> str:
    characters = email[:obfuscated_length]
    first, last = email.split("@")
    return characters + "*" * (len(first) - obfuscated_length) + "@" + last


class EmailfuscationFilter(logging.Filter):
    def __init__(self, name: str = "", obfuscated_length: int = 3) -> None:
        super().__init__(name)
        self.obfuscated_length = obfuscated_length

    def filter(self, record: logging.LogRecord) -> bool:
        if "email" in record.__dict__:
            record.email = obfuscated(record.email, self.obfuscated_length)
        return True


def configured_logging() -> None:
    

    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {
                "correlation_id": {
                    "()": "asgi_correlation_id.CorrelationIdFilter",
                    "uuid_length": 8 if isinstance(config, DevConfig) else 32,
                    "default_value": "-",
                },
                "email": {
                    "()": EmailfuscationFilter,
                    "obfuscated_length": 3 if isinstance(config, DevConfig) else 1,
                },
            },
            "formatters": {
                "console": {
                    "class": "logging.Formatter",
                    "datetimefmt": "%Y-%m-%d %H:%M:%S",
                    "format": "(%(correlation_id)s) %(asctime)s - %(levelname)s - %(name)s:%(lineno)d-%(message)s",
                },
                "file": {
                    "class": "pythonjsonlogger.jsonlogger.JsonFormatter",
                    "format": "%(asctime)s.%(msecs)03d  %(name)s []%(correlation_id)s %(levelname)-8s  %(message)s",
                },
            },
            "handlers": {
                "default": {
                    "class": "rich.logging.RichHandler",
                    "level": "DEBUG",
                    "formatter": "console",
                    "filters": ["correlation_id", "email"],
                },
                "rotating_file": {
                    "level": "DEBUG",
                    "formatter": "file",
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": "app.log",
                    "maxBytes": 10485760,
                    "backupCount": 5,
                    "encoding": "utf8",
                    "filters": ["correlation_id", "email"],
                },
                
            },
            "loggers": {
                "iosqlite": {"handlers": ["default"], "level": "WARNING"},
                "database": {"handlers": ["default"], "level": "WARNING"},
                "uvicorn": {"handlers": ["default", "rotating_file"], "level": "INFO"},
                "app": {
                    "handlers": ["default", "rotating_file"],
                    "level": "DEBUG" if isinstance(config, DevConfig) else "INFO",
                    "propagate": True,
                },
            },
        },
    )
