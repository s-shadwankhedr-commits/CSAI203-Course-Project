from datetime import date
from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request, g
from src.models.expense import Expense
from src.models.category import Category
from src.utils.decorators import login_required

# Blueprint
history_bp = Blueprint("history", __name__, url_prefix="/history")


# Routes
# get_expense_history
@history_bp.get("/")
@login_required
def get_expense_history():
    query = Expense.query.filter_by(user_id=g.user.user_id)

    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    category_id = request.args.get("category_id", "")
    min_amount = request.args.get("min_amount", "")
    max_amount = request.args.get("max_amount", "")

    if start_date:
        try:
            query = query.filter(Expense.expense_date >= date.fromisoformat(start_date))
        except ValueError:
            start_date = ""
    if end_date:
        try:
            query = query.filter(Expense.expense_date <= date.fromisoformat(end_date))
        except ValueError:
            end_date = ""
    if category_id.isdigit():
        query = query.filter(Expense.category_id == int(category_id))
    if min_amount:
        try:
            query = query.filter(Expense.amount >= Decimal(min_amount))
        except InvalidOperation:
            min_amount = ""
    if max_amount:
        try:
            query = query.filter(Expense.amount <= Decimal(max_amount))
        except InvalidOperation:
            max_amount = ""

    expenses = query.order_by(Expense.expense_date.desc()).all()
    categories = Category.query.filter(
        (Category.user_id == g.user.user_id) | (Category.isDefault.is_(True))
    ).order_by(Category.category_name).all()

    return render_template(
        "expenses/history.html",
        expenses=expenses,
        categories=categories,
        filters={
            "start_date": start_date,
            "end_date": end_date,
            "category_id": category_id,
            "min_amount": min_amount,
            "max_amount": max_amount,
        },
    )