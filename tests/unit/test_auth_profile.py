"""FR-01 registration, FR-02 login, FR-03 logout, FR-04 profile."""
from src.extensions import db
from src.models.user import User
from conftest import login, register


def test_fr01_register_valid_user_creates_account(app, client):
    response = register(client, "Alice", "alice@example.com")
    assert response.status_code == 302
    with app.app_context():
        assert User.query.filter_by(email="alice@example.com").count() == 1


def test_fr01_duplicate_email_and_short_password_rejected(app, client):
    register(client, "Alice", "alice@example.com")
    assert register(client, "Other", "alice@example.com").status_code == 400
    assert register(client, "Bob", "bob@example.com", password="short").status_code == 400
    with app.app_context():
        assert User.query.count() == 1


def test_fr02_login_success_and_wrong_password(client):
    register(client, "Alice", "alice@example.com")
    assert login(client, "alice@example.com", "wrong-password").status_code == 401
    ok = login(client, "alice@example.com")
    assert ok.status_code == 302 and "/analytics/" in ok.headers["Location"]


def test_fr03_logout_invalidates_session(alice):
    assert alice.get("/expenses/").status_code == 200
    alice.post("/auth/logout")
    response = alice.get("/expenses/")
    assert response.status_code == 302 and "/auth/login" in response.headers["Location"]


def test_fr04_profile_name_password_currency(app, alice, client):
    alice.post("/profile/update", data={"full_name": "Alice Renamed"})
    alice.post("/profile/currency", data={"currency": "USD"})
    alice.post("/profile/password", data={
        "current_password": "password123", "new_password": "newpassword9",
        "confirm_password": "newpassword9"})
    with app.app_context():
        user = User.query.filter_by(email="alice@example.com").one()
        assert user.full_name == "Alice Renamed"
        assert user.currency == "USD"
        assert user.check_password("newpassword9")
