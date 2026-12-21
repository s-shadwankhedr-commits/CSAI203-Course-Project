from datetime import date
from decimal import Decimal

from src.repositories.expense_repository import expense_repository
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
    total, count = expense_repository.total_and_count(user_id, start, end)
    total = money(total)
    average = (total / count).quantize(CENT) if count else money(0)
    return {"total": total, "count": count, "average": average}


# category_breakdown (FR-19)
def category_breakdown(user_id, month, year):
    start, end = month_range(month, year)
    rows = expense_repository.totals_by_category(user_id, start, end)

    items = [(name, money(total)) for _id, name, total in rows]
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


# previous_month
def previous_month(month, year):
    return (12, year - 1) if month == 1 else (month - 1, year)


# month_comparison (FR-24)
def month_comparison(user_id, month, year):
    """This month against the month before: totals, change, and a per-category table."""
    prev_month, prev_year = previous_month(month, year)
    current = monthly_summary(user_id, month, year)["total"]
    previous = monthly_summary(user_id, prev_month, prev_year)["total"]

    def percent_change(now, before):
        if before == 0:
            return None  # a change from zero has no percentage
        return ((now - before) / before * 100).quantize(Decimal("0.1"))

    start, end = month_range(month, year)
    p_start, p_end = month_range(prev_month, prev_year)
    now_by_cat = {cid: (name, money(t)) for cid, name, t in
                  expense_repository.totals_by_category(user_id, start, end)}
    before_by_cat = {cid: (name, money(t)) for cid, name, t in
                     expense_repository.totals_by_category(user_id, p_start, p_end)}
    rows = []
    for cid in set(now_by_cat) | set(before_by_cat):
        name = (now_by_cat.get(cid) or before_by_cat.get(cid))[0]
        now = now_by_cat.get(cid, (name, money(0)))[1]
        before = before_by_cat.get(cid, (name, money(0)))[1]
        rows.append({"name": name, "current": now, "previous": before,
                     "change": now - before, "percent": percent_change(now, before)})
    rows.sort(key=lambda r: (-abs(r["change"]), r["name"]))
    return {
        "current": current, "previous": previous, "change": current - previous,
        "percent": percent_change(current, previous),
        "previous_label": f"{MONTH_NAMES[prev_month - 1]} {prev_year}",
        "categories": rows,
    }
