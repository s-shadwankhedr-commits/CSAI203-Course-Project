from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from src.repositories.budget_repository import budget_repository
from src.repositories.category_repository import category_repository
from src.services import budget_service
from src.utils.decorators import login_required

# Blueprint
budget_bp = Blueprint("budget", __name__, url_prefix="/budgets")


# Helper functions
# get_category_budget
def get_category_budget(user_id, category_id, month, year):
    return budget_repository.find(user_id, category_id, month, year)


# Routes
# get_budgets
@budget_bp.get("/")
@login_required
def get_budgets():
    user_id = g.user.user_id
    budgets = budget_repository.for_user(user_id)
    categories = category_repository.available_to(user_id)
    statuses = budget_service.statuses_for_budgets(budgets)
    return render_template("budgets/budgets.html", budgets=budgets, categories=categories,
                           statuses=statuses)


# read_budget_form
def read_budget_form():
    try:
        category_id = int(request.form.get("category_id", ""))
        amount = Decimal(request.form.get("budget_amount", ""))
        month = int(request.form.get("month", ""))
        year = int(request.form.get("year", ""))
    except (ValueError, InvalidOperation):
        return None

    if amount <= 0 or not 1 <= month <= 12 or year < 2000:
        return None
    if not category_repository.get_available(category_id, g.user.user_id):
        return None
    return category_id, amount, month, year


# add_budget
@budget_bp.post("/add")
@login_required
def add_budget():
    values = read_budget_form()
    if not values:
        flash("Enter valid budget details. Amount must be greater than zero.", "error")
        return redirect(url_for("budget.get_budgets"))

    category_id, amount, month, year = values
    if get_category_budget(g.user.user_id, category_id, month, year):
        flash("A budget already exists for this category and month.", "error")
        return redirect(url_for("budget.get_budgets"))

    if budget_repository.create(g.user.user_id, category_id, amount, month, year):
        flash("Budget saved successfully.", "success")
    else:
        flash("A budget already exists for this category and month.", "error")
    return redirect(url_for("budget.get_budgets"))


# update_budget
@budget_bp.post("/<int:budget_id>/update")
@login_required
def update_budget(budget_id):
    budget = budget_repository.get_for_user_or_404(budget_id, g.user.user_id)
    values = read_budget_form()
    if not values:
        flash("Enter valid budget details. Amount must be greater than zero.", "error")
        return redirect(url_for("budget.get_budgets"))

    category_id, amount, month, year = values
    if budget_repository.find_duplicate(g.user.user_id, category_id, month, year, budget_id):
        flash("A budget already exists for this category and month.", "error")
    else:
        budget_repository.update(budget, category_id, amount, month, year)
        flash("Budget updated successfully.", "success")
    return redirect(url_for("budget.get_budgets"))