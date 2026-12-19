"""App factory, health check and configuration."""
import pytest

from app import create_app


def test_health_endpoint_and_index_redirects(client, alice):
    assert client.get("/health").get_json() == {"status": "ok"}
    assert "/auth/login" in client.get("/").headers["Location"]          # anonymous
    assert "/analytics/" in alice.get("/").headers["Location"]           # logged in


def test_production_refuses_the_default_secret_key(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_app({"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'x.db'}"})
