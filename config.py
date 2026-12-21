"""Configuration classes (Bonus 1B).

create_app("development" | "testing" | "production") picks one of these.
Values that must come from the environment (SECRET_KEY, DATABASE_URL) are read
when the app is created, not when this file is imported.
"""
import os

DEFAULT_SECRET_KEY = "dev-secret-change-me"


class BaseConfig:
    DEBUG = False
    TESTING = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SECRET_KEY = DEFAULT_SECRET_KEY
    SQLALCHEMY_DATABASE_URI = "sqlite:///expenses.db"

    @classmethod
    def from_environment(cls):
        """Settings taken from environment variables, when they are set."""
        values = {}
        if os.environ.get("SECRET_KEY"):
            values["SECRET_KEY"] = os.environ["SECRET_KEY"]
        if os.environ.get("DATABASE_URL"):
            values["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
        return values

    @classmethod
    def validate(cls, config):
        """Hook for rules a configuration must satisfy."""


class DevelopmentConfig(BaseConfig):
    DEBUG = False  # the debugger is switched on only with FLASK_DEBUG=1 (see app.py)


class TestingConfig(BaseConfig):
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

    @classmethod
    def from_environment(cls):
        return {}  # tests never read the developer's real database or key


class ProductionConfig(BaseConfig):
    @classmethod
    def validate(cls, config):
        if config["SECRET_KEY"] == DEFAULT_SECRET_KEY:
            raise RuntimeError("SECRET_KEY must be set when APP_ENV=production (see .env.example).")


CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def resolve_config_name(config_name=None):
    """Explicit name wins; otherwise APP_ENV; otherwise development."""
    name = config_name or os.environ.get("APP_ENV") or "development"
    if name not in CONFIGS:
        raise ValueError(f"Unknown configuration '{name}'. Use one of: {', '.join(CONFIGS)}")
    return name
