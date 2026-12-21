"""Bonus 1A/1B: application factory, configurations and blueprint registry."""
import pytest

from app import create_app
from config import CONFIGS, resolve_config_name
from src.blueprints import BLUEPRINTS


def test_factory_builds_each_configuration(tmp_path, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    testing = create_app("testing")
    assert testing.config["TESTING"] is True
    assert testing.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"
    development = create_app("development", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'd.db'}"})
    assert development.config["TESTING"] is False
    production = create_app("production", {"SECRET_KEY": "real", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'p.db'}"})
    assert production.config["DEBUG"] is False


def test_unknown_configuration_name_is_rejected():
    with pytest.raises(ValueError):
        create_app("staging")


def test_app_env_selects_configuration(monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    assert resolve_config_name() == "testing"
    monkeypatch.delenv("APP_ENV")
    assert resolve_config_name() == "development"
    assert set(CONFIGS) == {"development", "testing", "production"}


def test_every_blueprint_is_registered_once(app):
    names = [bp.name for bp in BLUEPRINTS]
    assert len(names) == len(set(names)) == 8
    assert set(names) <= set(app.blueprints)


def test_two_apps_do_not_share_state(tmp_path):
    first = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / '1.db'}"})
    second = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / '2.db'}"})
    first.config["SECRET_KEY"] = "changed"
    assert second.config["SECRET_KEY"] == "test-secret"


