"""Integration suite (Bonus 3): whole user journeys through app.test_client(),
crossing controller -> service -> repository -> SQLite. No mocks."""
from decimal import Decimal

from conftest import add_expense, login, register, user_id
from src.models.budget import Budget
from src.models.expense import Expense
from src.models.group import Group
from src.models.user import User
from src.services.group_service import compute_balances


def text(response):
    return response.get_data(as_text=True)


def test_journey_register_login_profile_logout(app, client):
    assert register(client, "Dina", "dina@example.com").status_code == 302
    assert "Incorrect email" in text(login(client, "dina@example.com", "wrong-password"))
    assert login(client, "dina@example.com").status_code == 302
    client.post("/profile/update", data={"full_name": "Dina K"})
    client.post("/profile/currency", data={"currency": "USD"})
    client.post("/profile/currency", data={"currency": "XXX"})
    client.post("/profile/password", data={"current_password": "password123",
                                          "new_password": "newpass1234", "confirm_password": "newpass1234"})
    page = text(client.get("/profile/"))
    assert "Dina K" in page
    with app.app_context():
        user = User.query.filter_by(email="dina@example.com").one()
        assert user.currency == "USD" and user.check_password("newpass1234")
    client.post("/auth/logout")
    assert "/auth/login" in client.get("/profile/").headers["Location"]


def test_profile_validation_errors(app, alice):
    assert "Name cannot be empty" in text(alice.post("/profile/update", data={"full_name": " "}, follow_redirects=True))
    assert "too long" in text(alice.post("/profile/update", data={"full_name": "x" * 101}, follow_redirects=True))
    assert "incorrect" in text(alice.post("/profile/password", data={
        "current_password": "nope", "new_password": "newpass1234", "confirm_password": "newpass1234"}, follow_redirects=True))
    assert "at least" in text(alice.post("/profile/password", data={
        "current_password": "password123", "new_password": "short", "confirm_password": "short"}, follow_redirects=True))
    assert "do not match" in text(alice.post("/profile/password", data={
        "current_password": "password123", "new_password": "newpass1234", "confirm_password": "different1"}, follow_redirects=True))


def test_registration_validation_and_redirect_when_logged_in(app, client, alice):
    assert register(client, "", "a@b.co").status_code == 400
    assert register(client, "Bad", "not-an-email").status_code == 400
    assert register(client, "Short", "short@example.com", "123").status_code == 400
    assert register(client, "Dup", "alice@example.com").status_code == 400
    assert "/analytics/" in alice.get("/auth/login").headers["Location"]
    assert "/analytics/" in alice.get("/auth/register").headers["Location"]


def test_journey_categories_expenses_budget_alert_history_export(app, alice, cat):
    alice.post("/categories/add", data={"category_name": "Coffee"})
    alice.post("/categories/add", data={"category_name": " "})
    page = text(alice.get("/categories/"))
    assert "Coffee" in page
    with app.app_context():
        from src.models.category import Category
        coffee = Category.query.filter_by(category_name="Coffee").one().category_id
    alice.post(f"/categories/{coffee}/update", data={"category_name": "Cafe"})
    alice.post(f"/categories/{coffee}/update", data={"category_name": ""})
    alice.post("/budgets/add", data={"category_id": coffee, "budget_amount": "100", "month": "11", "year": "2026"})
    first = text(add_expense(alice, 85, coffee, description="latte beans"))
    assert "Budget warning" in first
    assert "Over budget" in text(add_expense(alice, 30, coffee, description="cake"))
    assert "Cafe" in text(alice.get("/history/?category_id=%d" % coffee))
    assert "latte beans" in text(alice.get("/analytics/export.csv"))
    assert "Reassign expenses" in text(alice.post(f"/categories/{coffee}/delete", follow_redirects=True))
    assert alice.post("/categories/999/delete").status_code == 404


def test_category_delete_when_unused_and_default_is_protected(app, alice, cat):
    alice.post("/categories/add", data={"category_name": "Temp"})
    with app.app_context():
        from src.models.category import Category
        temp = Category.query.filter_by(category_name="Temp").one().category_id
    assert "deleted successfully" in text(alice.post(f"/categories/{temp}/delete", follow_redirects=True))
    assert alice.post(f"/categories/{cat('Food')}/delete").status_code == 404


def test_budget_validation_update_and_duplicates(app, alice, cat):
    food, bills = cat("Food"), cat("Bills")
    good = {"category_id": food, "budget_amount": "200", "month": "11", "year": "2026"}
    assert "saved successfully" in text(alice.post("/budgets/add", data=good, follow_redirects=True))
    assert "already exists" in text(alice.post("/budgets/add", data=good, follow_redirects=True))
    assert "valid budget" in text(alice.post("/budgets/add", data={**good, "budget_amount": "-5"}, follow_redirects=True))
    assert "valid budget" in text(alice.post("/budgets/add", data={**good, "month": "13"}, follow_redirects=True))
    assert "valid budget" in text(alice.post("/budgets/add", data={**good, "category_id": "999"}, follow_redirects=True))
    alice.post("/budgets/add", data={**good, "category_id": bills})
    with app.app_context():
        budgets = {b.category_id: b.budget_id for b in Budget.query.all()}
    assert "already exists" in text(alice.post(f"/budgets/{budgets[bills]}/update", data=good, follow_redirects=True))
    assert "valid budget" in text(alice.post(f"/budgets/{budgets[bills]}/update", data={**good, "budget_amount": "0"}, follow_redirects=True))
    assert "updated successfully" in text(alice.post(f"/budgets/{budgets[bills]}/update",
                                                      data={**good, "category_id": bills, "budget_amount": "300"}, follow_redirects=True))
    assert alice.post("/budgets/9999/update", data=good).status_code == 404
    with app.app_context():
        assert Budget.query.get(budgets[bills]).budget_amount == Decimal("300.00")


def test_expense_edit_delete_and_validation(app, alice, bob, cat):
    add_expense(alice, 10, cat("Food"), description="one")
    with app.app_context():
        expense_id = Expense.query.one().expense_id
    data = {"description": "edited", "amount": "12.50", "category_id": cat("Bills"), "expense_date": "2026-11-11"}
    assert "updated successfully" in text(alice.post(f"/expenses/{expense_id}/update", data=data, follow_redirects=True))
    assert "Please fill in" in text(alice.post(f"/expenses/{expense_id}/update", data={**data, "description": ""}, follow_redirects=True))
    assert "valid expense" in text(alice.post("/expenses/add", data={**data, "amount": "abc"}, follow_redirects=True))
    assert "greater than zero" in text(alice.post("/expenses/add", data={**data, "amount": "0"}, follow_redirects=True))
    assert "valid category" in text(alice.post("/expenses/add", data={**data, "category_id": "999"}, follow_redirects=True))
    assert "250 characters" in text(alice.post("/expenses/add", data={**data, "description": "x" * 251}, follow_redirects=True))
    assert "not found" in text(bob.post(f"/expenses/{expense_id}/update", data=data, follow_redirects=True))
    assert "not found" in text(bob.post(f"/expenses/{expense_id}/delete", follow_redirects=True))
    assert "deleted successfully" in text(alice.post(f"/expenses/{expense_id}/delete", follow_redirects=True))
    with app.app_context():
        assert Expense.query.count() == 0


def test_history_filters_and_bad_input(alice, cat):
    add_expense(alice, 10, cat("Food"), date="2026-10-01", description="old")
    add_expense(alice, 99, cat("Food"), date="2026-11-01", description="new")
    page = text(alice.get("/history/?start_date=2026-10-15&end_date=2026-11-30&min_amount=50&max_amount=200"))
    assert "new" in page and ">old<" not in page
    page = text(alice.get("/history/?start_date=bad&end_date=bad&min_amount=x&max_amount=y"))
    assert "new" in page and "old" in page


def test_journey_group_bill_split_settle_and_suggest(app, alice, bob, carol):
    alice.post("/groups/create", data={"group_name": "Trip"})
    assert "Please enter a group name" in text(alice.post("/groups/create", data={"group_name": ""}, follow_redirects=True))
    with app.app_context():
        group_id = Group.query.one().group_id
    for email in ("bob@example.com", "carol@example.com"):
        alice.post(f"/groups/{group_id}/members/add", data={"email": email})
    assert "No registered user" in text(alice.post(f"/groups/{group_id}/members/add", data={"email": "ghost@example.com"}, follow_redirects=True))
    a, b, c = (user_id(app, e) for e in ("alice@example.com", "bob@example.com", "carol@example.com"))

    bill = {"description": "hotel", "amount": "300", "expense_date": "2026-11-10", "payer_id": str(a),
            "split_type": "Equal", "participants": [str(a), str(b), str(c)]}
    assert "Shared expense saved" in text(alice.post(f"/groups/{group_id}/expenses/add", data=bill, follow_redirects=True))
    custom = {**bill, "description": "dinner", "amount": "100", "split_type": "Custom", "payer_id": str(b),
              f"share_{a}": "20", f"share_{b}": "30", f"share_{c}": "50"}
    alice.post(f"/groups/{group_id}/expenses/add", data=custom)
    with app.app_context():
        balances = compute_balances(group_id)
    # bill 1: Alice paid 300, 100 each. bill 2: Bob paid 100, shares 20/30/50.
    assert (balances[a], balances[b], balances[c]) == (Decimal("180.00"), Decimal("-30.00"), Decimal("-150.00"))
    assert sum(balances.values()) == Decimal("0.00")

    page = text(carol.get(f"/groups/{group_id}"))
    assert "pays" in page                                    # FR-25 suggestions
    settle = {"payer_id": str(c), "receiver_id": str(a), "amount": "150", "settlement_date": "2026-11-12"}
    assert "Settlement recorded" in text(carol.post(f"/groups/{group_id}/settlements/add", data=settle, follow_redirects=True))
    assert "exceeds" in text(carol.post(f"/groups/{group_id}/settlements/add", data={**settle, "amount": "5000"}, follow_redirects=True))


def test_group_form_validation_and_access_control(app, alice, bob, carol):
    alice.post("/groups/create", data={"group_name": "Flat"})
    with app.app_context():
        group_id = Group.query.one().group_id
    alice.post(f"/groups/{group_id}/members/add", data={"email": "bob@example.com"})
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    base = {"description": "x", "amount": "10", "expense_date": "2026-11-10", "payer_id": str(a),
            "split_type": "Equal", "participants": [str(a), str(b)]}
    url = f"/groups/{group_id}/expenses/add"
    for bad, message in (
        ({"description": ""}, "Enter a description"), ({"amount": "0"}, "greater than zero"),
        ({"expense_date": "nope"}, "valid date"), ({"payer_id": "x"}, "valid payer"),
        ({"participants": ["x"]}, "valid payer"), ({"split_type": "Percent"}, "valid split type"),
        ({"payer_id": "999"}, "payer must be a member"), ({"participants": []}, "at least one"),
    ):
        assert message in text(alice.post(url, data={**base, **bad}, follow_redirects=True)), bad
    settle_url = f"/groups/{group_id}/settlements/add"
    good = {"payer_id": str(b), "receiver_id": str(a), "amount": "5", "settlement_date": "2026-11-12"}
    for bad, message in (({"amount": "0"}, "greater than zero"), ({"settlement_date": "x"}, "valid date"),
                         ({"payer_id": "x"}, "valid payer"), ({"receiver_id": str(b)}, "different members")):
        assert message in text(alice.post(settle_url, data={**good, **bad}, follow_redirects=True)), bad
    assert carol.get(f"/groups/{group_id}").status_code == 404            # not a member
    assert alice.get("/groups/9999").status_code == 404
    assert bob.post(f"/groups/{group_id}/members/{b}/remove").status_code == 403
    assert "owner cannot be removed" in text(alice.post(f"/groups/{group_id}/members/{a}/remove", follow_redirects=True))
    assert "not a member" in text(alice.post(f"/groups/{group_id}/members/999/remove", follow_redirects=True))
    assert "already a member" in text(alice.post(f"/groups/{group_id}/members/add", data={"email": "bob@example.com"}, follow_redirects=True))
    assert "not found" in text(alice.post(f"/groups/{group_id}/expenses/999/delete", follow_redirects=True))
    assert "Member removed" in text(alice.post(f"/groups/{group_id}/members/{b}/remove", follow_redirects=True))


def test_dashboard_month_selection_and_unknown_export(alice, cat):
    add_expense(alice, 40, cat("Food"), date="2026-09-03")
    assert "40.00" in text(alice.get("/analytics/?month=9&year=2026"))
    assert "Compared with Aug 2026" in text(alice.get("/analytics/?month=9&year=2026"))
    assert alice.get("/analytics/?month=99&year=abc").status_code == 200   # falls back to today
    assert alice.get("/analytics/export.xml").status_code == 404
