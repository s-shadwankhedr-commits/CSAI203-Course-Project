from datetime import date
from decimal import Decimal

from sqlalchemy import func

from src.extensions import db
from src.models.category import Category
from src.models.expense import Expense
from src.services.budget_service import month_range

CENT = Decimal("0.01")
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# money
def money(value):
    return Decimal(str(value or 0)).quantize(CENT)


# monthly_summary (FR-19)
def monthly_summary(user_id, month, year):
    start, end = month_range(month, year)
    total, count = db.session.query(
        func.coalesce(func.sum(Expense.amount), 0), func.count(Expense.expense_id)
    ).filter(
        Expense.user_id == user_id,
        Expense.expense_date >= start,
        Expense.expense_date < end,
    ).one()
    total = money(total)
    average = (total / count).quantize(CENT) if count else money(0)
    return {"total": total, "count": count, "average": average}


# category_breakdown (FR-19)
def category_breakdown(user_id, month, year):
    start, end = month_range(month, year)
    rows = db.session.query(
        Category.category_name, func.sum(Expense.amount)
    ).join(Category, Category.category_id == Expense.category_id).filter(
        Expense.user_id == user_id,
        Expense.expense_date >= start,
        Expense.expense_date < end,
    ).group_by(Category.category_id, Category.category_name).all()

    items = [(name, money(total)) for name, total in rows]
    grand_total = sum((total for _, total in items), money(0))
    result = []
    for name, total in sorted(items, key=lambda item: (-item[1], item[0])):
        percent = (total / grand_total * 100).quantize(Decimal("0.1")) if grand_total else Decimal("0.0")
        result.append({"name": name, "total": total, "percent": percent})
    return result


# monthly_trend (FR-19)
def monthly_trend(user_id, month, year, months=6):
    """Totals for the selected month and the (months - 1) months before it."""
    points = []
    current_month, current_year = month, year
    for _ in range(months):
        points.append((current_month, current_year))
        current_month -= 1
        if current_month == 0:
            current_month, current_year = 12, current_year - 1
    points.reverse()

    trend = []
    for m, y in points:
        total = monthly_summary(user_id, m, y)["total"]
        trend.append({"label": f"{MONTH_NAMES[m - 1]} {y}", "total": total})
    highest = max((point["total"] for point in trend), default=money(0))
    for point in trend:
        point["height"] = int(point["total"] / highest * 100) if highest else 0
    return trend


# parse_month_year
def parse_month_year(month_text, year_text):
    """Fall back to the current month when the input is missing or invalid."""
    today = date.today()
    try:
        month, year = int(month_text), int(year_text)
        if 1 <= month <= 12 and 2000 <= year <= 2100:
            return month, year
    except (TypeError, ValueError):
        pass
    return today.month, today.year
