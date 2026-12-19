"""NFR-02: salted password hashes and access control between two accounts."""
from src.models.budget import Budget
from src.models.category import Category
from src.models.expense import Expense
from src.models.user import User
from conftest import add_expense, user_id
from test_groups import make_group


def test_nfr02_passwords_are_stored_as_salted_adaptive_hashes(app, alice, bob):
    with app.app_context():
        hashes = [u.password for u in User.query.all()]
    assert all("password123" not in h for h in hashes)
    assert all(h.startswith(("scrypt:", "pbkdf2:")) for h in hashes)
    assert len(set(hashes)) == 2          # same password, different salt -> different hash


def test_nfr02_anonymous_users_are_redirected_from_every_private_page(client):
    for path in ["/expenses/", "/history/", "/budgets/", "/categories/", "/profile/",
                 "/groups/", "/analytics/", "/analytics/export.csv"]:
        response = client.get(path)
        assert response.status_code == 302 and "/auth/login" in response.headers["Location"], path


def test_nfr02_user_cannot_change_or_delete_another_users_expense(app, alice, bob, cat):
    add_expense(alice, 50, cat("Food"))
    with app.app_context():
        expense_id = Expense.query.one().expense_id
    bob.post(f"/expenses/{expense_id}/update", data={
        "description": "hacked", "amount": "1", "category_id": str(cat("Food")),
        "expense_date": "2026-11-10"})
    bob.post(f"/expenses/{expense_id}/delete")
    with app.app_context():
        expense = Expense.query.one()
        assert expense.description == "item" and float(expense.amount) == 50.0


def test_nfr02_user_cannot_change_another_users_budget_or_category(app, alice, bob, cat):
    alice.post("/budgets/add", data={"category_id": str(cat("Food")), "budget_amount": "100",
                                     "month": "11", "year": "2026"})
    alice.post("/categories/add", data={"category_name": "Private"})
    with app.app_context():
        budget_id = Budget.query.one().budget_id
        category_id = Category.query.filter_by(category_name="Private").one().category_id
    assert bob.post(f"/budgets/{budget_id}/update", data={
        "category_id": str(cat("Food")), "budget_amount": "999", "month": "11",
        "year": "2026"}).status_code == 404
    assert bob.post(f"/categories/{category_id}/delete").status_code == 404
    with app.app_context():
        assert float(Budget.query.one().budget_amount) == 100.0
        assert Category.query.filter_by(category_name="Private").count() == 1


def test_nfr02_non_member_cannot_view_or_change_a_group(app, alice, carol):
    group_id = make_group(app, alice, members=())
    c = user_id(app, "carol@example.com")
    assert carol.get(f"/groups/{group_id}").status_code == 404
    assert carol.post(f"/groups/{group_id}/members/add", data={"email": "carol@example.com"}).status_code == 404
    assert carol.post(f"/groups/{group_id}/expenses/add", data={
        "description": "x", "amount": "10", "expense_date": "2026-11-10",
        "payer_id": str(c), "split_type": "Equal", "participants": [str(c)]}).status_code == 404
