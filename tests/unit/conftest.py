import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app import create_app  # noqa: E402
from src.extensions import db  # noqa: E402
from src.models.category import Category  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    """A fresh app with its own empty SQLite file for every test."""
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
        "SECRET_KEY": "test-secret",
    })
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, name, email, password="password123"):
    return client.post("/auth/register", data={
        "full_name": name, "email": email, "password": password})


def login(client, email, password="password123"):
    return client.post("/auth/login", data={"email": email, "password": password})


@pytest.fixture()
def make_user(app):
    """Returns a function that registers + logs in a user and gives back a client."""
    def _make(name, email):
        user_client = app.test_client()
        register(user_client, name, email)
        login(user_client, email)
        return user_client
    return _make


@pytest.fixture()
def alice(make_user):
    return make_user("Alice", "alice@example.com")


@pytest.fixture()
def bob(make_user):
    return make_user("Bob", "bob@example.com")


@pytest.fixture()
def carol(make_user):
    return make_user("Carol", "carol@example.com")


@pytest.fixture()
def cat(app):
    """Look up a default category id by name."""
    def _cat(name):
        with app.app_context():
            return Category.query.filter_by(category_name=name, isDefault=True).one().category_id
    return _cat


def user_id(app, email):
    from src.models.user import User
    with app.app_context():
        return User.query.filter_by(email=email).one().user_id


def add_expense(client, amount, category_id, date="2026-11-10", description="item"):
    return client.post("/expenses/add", data={
        "description": description, "amount": str(amount),
        "category_id": str(category_id), "expense_date": date}, follow_redirects=True)
