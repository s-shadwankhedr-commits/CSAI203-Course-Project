from datetime import date
from decimal import Decimal

from src.repositories.budget_repository import budget_repository
from src.repositories.category_repository import category_repository
from src.repositories.expense_repository import expense_repository

ZERO = Decimal("0.00")
WARNING_RATIO = Decimal("0.80")  # FR-18: warn at 80%
LEVEL_OK = "ok"
LEVEL_WARNING = "warning"
LEVEL_OVER = "over"


# month_range
def month_range(month, year):
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


# month_spent
def month_spent(user_id, category_id, month, year):
    start, end = month_range(month, year)
    total, _count = expense_repository.total_and_count(user_id, start, end, category_id)
    return Decimal(str(total)).quantize(Decimal("0.01"))


# budget_status (FR-18)
def budget_status(budget):
    """Recalculated from the expenses every time, so it always matches them."""
    spent = month_spent(budget.user_id, budget.category_id, budget.month, budget.year)
    limit = Decimal(budget.budget_amount)
    percent = (spent / limit * 100) if limit > 0 else Decimal(0)
    if spent > limit:
        level = LEVEL_OVER
    elif spent >= limit * WARNING_RATIO:
        level = LEVEL_WARNING
    else:
        level = LEVEL_OK
    return {
        "budget": budget,
        "spent": spent,
        "limit": limit,
        "percent": percent.quantize(Decimal("0.1")),
        "level": level,
    }


# statuses_for_budgets
def statuses_for_budgets(budgets):
    return {budget.budget_id: budget_status(budget) for budget in budgets}


# alerts_for_month
def alerts_for_month(user_id, month, year):
    budgets = budget_repository.for_month(user_id, month, year)
    results = [budget_status(budget) for budget in budgets]
    flagged = [item for item in results if item["level"] != LEVEL_OK]
    for item in flagged:
        item["message"] = alert_text(item)
    return flagged


# alert_message_for_expense
def alert_message_for_expense(user_id, category_id, expense_date):
    """Text shown right after an expense is saved, or None if no alert applies."""
    budget = get_budget(user_id, category_id, expense_date.month, expense_date.year)
    if budget is None:
        return None
    status = budget_status(budget)
    if status["level"] == LEVEL_OK:
        return None
    return alert_text(status)


# get_budget
def get_budget(user_id, category_id, month, year):
    return budget_repository.find(user_id, category_id, month, year)


# alert_text
def alert_text(status):
    category = category_repository.get(status["budget"].category_id)
    label = category.category_name if category else "this category"
    if status["level"] == LEVEL_OVER:
        return (f"Over budget: {label} spending is {status['spent']} of {status['limit']} "
                f"({status['percent']}%).")
    return (f"Budget warning: {label} spending reached {status['percent']}% "
            f"({status['spent']} of {status['limit']}).")
