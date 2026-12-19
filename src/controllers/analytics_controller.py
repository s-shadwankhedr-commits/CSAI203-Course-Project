import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, Response, g, render_template, request

from src.models.category import Category
from src.models.expense import Expense
from src.services import analytics_service, budget_service
from src.utils.decorators import login_required

# Blueprint
analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")

CSV_HEADER = ["Date", "Category", "Description", "Amount"]
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


# Routes
# dashboard (FR-19)
@analytics_bp.get("/")
@login_required
def dashboard():
    month, year = analytics_service.parse_month_year(
        request.args.get("month"), request.args.get("year")
    )
    user_id = g.user.user_id
    return render_template(
        "analytics/analytics.html",
        month=month, year=year,
        month_names=analytics_service.MONTH_NAMES,
        summary=analytics_service.monthly_summary(user_id, month, year),
        breakdown=analytics_service.category_breakdown(user_id, month, year),
        trend=analytics_service.monthly_trend(user_id, month, year),
        alerts=budget_service.alerts_for_month(user_id, month, year),
    )


# filtered_expenses
def filtered_expenses(user_id, args):
    """Same filters as the history page: date range, category, amount range."""
    query = Expense.query.filter_by(user_id=user_id)

    def parse_date(text):
        try:
            return date.fromisoformat(text) if text else None
        except ValueError:
            return None

    def parse_amount(text):
        try:
            return Decimal(text) if text else None
        except InvalidOperation:
            return None

    start, end = parse_date(args.get("start_date", "")), parse_date(args.get("end_date", ""))
    low, high = parse_amount(args.get("min_amount", "")), parse_amount(args.get("max_amount", ""))
    category_id = args.get("category_id", "")

    if start:
        query = query.filter(Expense.expense_date >= start)
    if end:
        query = query.filter(Expense.expense_date <= end)
    if category_id.isdigit():
        query = query.filter(Expense.category_id == int(category_id))
    if low is not None and low.is_finite():
        query = query.filter(Expense.amount >= low)
    if high is not None and high.is_finite():
        query = query.filter(Expense.amount <= high)
    return query.order_by(Expense.expense_date.desc(), Expense.expense_id.desc()).all()


# safe_cell
def safe_cell(text):
    """Stop spreadsheet programs from running a cell as a formula."""
    text = str(text)
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


# export_csv (FR-20)
@analytics_bp.get("/export.csv")
@login_required
def export_csv():
    expenses = filtered_expenses(g.user.user_id, request.args)
    names = {c.category_id: c.category_name for c in Category.query.filter(
        (Category.user_id == g.user.user_id) | (Category.isDefault.is_(True))).all()}

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADER)
    for expense in expenses:
        writer.writerow([
            expense.expense_date.isoformat(),
            safe_cell(names.get(expense.category_id, "")),
            safe_cell(expense.description),
            f"{expense.amount:.2f}",
        ])

    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=expense_report.csv"},
    )
