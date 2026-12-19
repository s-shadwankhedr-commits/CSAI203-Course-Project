from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from sqlalchemy import text

from src.extensions import db
from src.models.expense import Expense
from src.services import budget_service
from src.utils.decorators import login_required


# Blueprint
expense_bp = Blueprint("expense", __name__, url_prefix="/expenses")

PER_PAGE = 50  # rows per page on the personal expenses list


# Helper functions
# get_user_categories
def get_user_categories():
    """Get the current user's categories and shared default categories."""
    query = text("""
        SELECT category_id, category_name
        FROM Categories
        WHERE user_id = :user_id OR isDefault = 1
        ORDER BY category_name
    """)
    return db.session.execute(query, {"user_id": g.user.user_id}).mappings().all()


# category_is_available
def category_is_available(category_id):
    """Make sure the selected category belongs to this user or is a default."""
    if not category_id:
        return False

    query = text("""
        SELECT category_id
        FROM Categories
        WHERE category_id = :category_id
          AND (user_id = :user_id OR isDefault = 1)
        LIMIT 1
    """)
    result = db.session.execute(
        query,
        {"category_id": category_id, "user_id": g.user.user_id}
    ).first()
    return result is not None


# flash_budget_alert (FR-18)
def flash_budget_alert(user_id, category_id, expense_date):
    message = budget_service.alert_message_for_expense(user_id, category_id, expense_date)
    if message:
        flash(message, "warning")


# read_expense_form
def read_expense_form():
    """Read and validate the fields shared by add and edit."""
    description = request.form.get("description", "").strip()
    amount_text = request.form.get("amount", "").strip()
    category_text = request.form.get("category_id", "").strip()
    date_text = request.form.get("expense_date", "").strip()

    if not all([description, amount_text, category_text, date_text]):
        return None, "Please fill in all fields."

    if len(description) > 250:
        return None, "Description must be 250 characters or less."

    try:
        amount = Decimal(amount_text)
        category_id = int(category_text)
        expense_date = date.fromisoformat(date_text)
    except (InvalidOperation, ValueError):
        return None, "Please enter valid expense details."

    if not amount.is_finite() or amount <= 0:
        return None, "Amount must be greater than zero."

    if not category_is_available(category_id):
        return None, "Please choose a valid category."

    return {
        "description": description,
        "amount": amount,
        "category_id": category_id,
        "expense_date": expense_date
    }, None


# Routes
# expenses_page
@expense_bp.route("/", methods=["GET"])
@login_required
def expenses_page():
    categories = get_user_categories()

    page = request.args.get("page", 1, type=int)
    pagination = (
        Expense.query
        .filter_by(user_id=g.user.user_id)
        .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
        .paginate(page=page, per_page=PER_PAGE, error_out=False)
    )
    expenses = pagination.items

    # The category names are loaded separately so this file can work
    # with the Category model added by the other team member.
    category_names = {}
    for row in categories:
        category_names[row["category_id"]] = row["category_name"]

    return render_template(
        "expenses/expenses.html",
        expenses=expenses,
        pagination=pagination,
        categories=categories,
        category_names=category_names,
        alerts=budget_service.alerts_for_month(
            g.user.user_id, date.today().month, date.today().year)
    )


# add_expense
@expense_bp.route("/add", methods=["POST"])
@login_required
def add_expense():
    data, error = read_expense_form()

    if error:
        flash(error, "error")
        return redirect(url_for("expense.expenses_page"))

    expense = Expense(
        user_id=g.user.user_id,
        category_id=data["category_id"],
        description=data["description"],
        amount=data["amount"],
        expense_date=data["expense_date"]
    )

    db.session.add(expense)
    db.session.commit()

    flash("Expense added successfully.", "success")
    flash_budget_alert(g.user.user_id, data["category_id"], data["expense_date"])
    return redirect(url_for("expense.expenses_page"))


# update_expense
@expense_bp.route("/<int:expense_id>/update", methods=["POST"])
@login_required
def update_expense(expense_id):
    expense = Expense.query.filter_by(
        expense_id=expense_id,
        user_id=g.user.user_id
    ).first()

    if expense is None:
        flash("Expense not found.", "error")
        return redirect(url_for("expense.expenses_page"))

    data, error = read_expense_form()
    if error:
        flash(error, "error")
        return redirect(url_for("expense.expenses_page"))

    expense.description = data["description"]
    expense.amount = data["amount"]
    expense.category_id = data["category_id"]
    expense.expense_date = data["expense_date"]

    db.session.commit()
    flash("Expense updated successfully.", "success")
    flash_budget_alert(g.user.user_id, data["category_id"], data["expense_date"])
    return redirect(url_for("expense.expenses_page"))


# delete_expense
@expense_bp.route("/<int:expense_id>/delete", methods=["POST"])
@login_required
def delete_expense(expense_id):
    expense = Expense.query.filter_by(
        expense_id=expense_id,
        user_id=g.user.user_id
    ).first()

    if expense is None:
        flash("Expense not found.", "error")
        return redirect(url_for("expense.expenses_page"))

    db.session.delete(expense)
    db.session.commit()

    flash("Expense deleted successfully.", "success")
    return redirect(url_for("expense.expenses_page"))