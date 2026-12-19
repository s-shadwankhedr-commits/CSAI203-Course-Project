"""FR-17 monthly budgets and FR-18 alerts."""
from src.models.budget import Budget
from conftest import add_expense


def set_budget(client, category_id, amount, month=11, year=2026):
    return client.post("/budgets/add", data={
        "category_id": str(category_id), "budget_amount": str(amount),
        "month": str(month), "year": str(year)})


def test_fr17_one_budget_per_category_and_month(app, alice, cat):
    set_budget(alice, cat("Food"), 3000)
    set_budget(alice, cat("Food"), 4000)                    # duplicate -> rejected
    with app.app_context():
        assert Budget.query.count() == 1


def test_fr18_warning_at_80_percent_and_over_budget_above_100(alice, cat):
    set_budget(alice, cat("Food"), 3000)
    add_expense(alice, 2400, cat("Food"))
    page = alice.get("/budgets/").get_data(as_text=True)
    assert "alert-warning" in page and "alert-over" not in page
    add_expense(alice, 800, cat("Food"))                     # total 3200
    page = alice.get("/budgets/").get_data(as_text=True)
    assert "alert-over" in page


def test_fr18_no_alert_under_80_percent_and_recalculates_after_delete(app, alice, cat):
    set_budget(alice, cat("Food"), 1000)
    add_expense(alice, 900, cat("Food"))
    assert "alert-warning" in alice.get("/budgets/").get_data(as_text=True)
    from src.models.expense import Expense
    with app.app_context():
        expense_id = Expense.query.one().expense_id
    alice.post(f"/expenses/{expense_id}/delete")
    page = alice.get("/budgets/").get_data(as_text=True)
    assert "alert-warning" not in page and "alert-over" not in page


def test_fr18_flash_message_after_saving_an_expense_that_crosses_80_percent(alice, cat):
    set_budget(alice, cat("Food"), 1000)
    response = add_expense(alice, 850, cat("Food"))
    assert "Budget warning" in response.get_data(as_text=True)
