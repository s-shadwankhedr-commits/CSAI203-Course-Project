"""FR-05 to FR-09: personal expenses, categories, history."""
from decimal import Decimal

from src.models.category import Category
from src.models.expense import Expense
from conftest import add_expense


def amounts(app):
    with app.app_context():
        return sorted(Decimal(e.amount) for e in Expense.query.all())


def test_fr05_add_expense_and_reject_non_positive(app, alice, cat):
    add_expense(alice, "50.00", cat("Transport"))
    add_expense(alice, "-5", cat("Transport"))
    add_expense(alice, "0", cat("Transport"))
    assert amounts(app) == [Decimal("50.00")]


def test_fr06_edit_expense_updates_values(app, alice, cat):
    add_expense(alice, "100", cat("Food"))
    with app.app_context():
        expense_id = Expense.query.one().expense_id
    alice.post(f"/expenses/{expense_id}/update", data={
        "description": "dinner", "amount": "120", "category_id": str(cat("Food")),
        "expense_date": "2026-11-10"})
    assert amounts(app) == [Decimal("120.00")]


def test_fr07_delete_expense_removes_it(app, alice, cat):
    add_expense(alice, "200", cat("Shopping"))
    with app.app_context():
        expense_id = Expense.query.one().expense_id
    alice.post(f"/expenses/{expense_id}/delete")
    assert amounts(app) == []


def test_fr08_default_custom_categories_and_delete_rule(app, alice, cat):
    alice.post("/categories/add", data={"category_name": "Cinema"})
    with app.app_context():
        custom = Category.query.filter_by(category_name="Cinema").one().category_id
        assert Category.query.filter_by(isDefault=True).count() >= 5
    alice.post(f"/categories/{custom}/update", data={"category_name": "Movies"})
    add_expense(alice, "30", custom)
    alice.post(f"/categories/{custom}/delete")          # blocked: it has an expense
    with app.app_context():
        assert Category.query.filter_by(category_name="Movies").count() == 1
        Expense.query.delete()
        from src.extensions import db
        db.session.commit()
    alice.post(f"/categories/{custom}/delete")          # allowed now
    with app.app_context():
        assert Category.query.filter_by(category_name="Movies").count() == 0


def test_fr09_history_filters_by_category_date_and_amount(alice, cat):
    add_expense(alice, "10", cat("Food"), "2026-10-05", "old-food")
    add_expense(alice, "70", cat("Food"), "2026-11-05", "new-food")
    add_expense(alice, "40", cat("Rent"), "2026-11-06", "new-rent")
    page = alice.get(f"/history/?category_id={cat('Food')}&start_date=2026-11-01").get_data(as_text=True)
    assert "new-food" in page and "old-food" not in page and "new-rent" not in page
    page = alice.get("/history/?min_amount=50").get_data(as_text=True)
    assert "new-food" in page and "new-rent" not in page
