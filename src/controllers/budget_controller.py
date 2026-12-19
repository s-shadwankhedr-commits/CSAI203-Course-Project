from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from sqlalchemy.exc import IntegrityError
from src.extensions import db
from src.models.budget import Budget
from src.models.category import Category
from src.services import budget_service
from src.utils.decorators import login_required

# Blueprint
budget_bp = Blueprint("budget", __name__, url_prefix="/budgets")


# Helper functions
# get_category_budget
def get_category_budget(user_id, category_id, month, year):
    return Budget.query.filter_by(
        user_id=user_id, category_id=category_id, month=month, year=year
    ).first()


# Routes
# get_budgets
@budget_bp.get("/")
@login_required
def get_budgets():
    user_id = g.user.user_id
    budgets = Budget.query.filter_by(user_id=user_id).order_by(
        Budget.year.desc(), Budget.month.desc()
    ).all()
    categories = Category.query.filter(
        (Category.user_id == user_id) | (Category.isDefault.is_(True))
    ).order_by(Category.category_name).all()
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
    category = Category.query.filter(
        Category.category_id == category_id,
        (Category.user_id == g.user.user_id) | (Category.isDefault.is_(True))
    ).first()
    if not category:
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

    db.session.add(Budget(
        user_id=g.user.user_id, category_id=category_id,
        budget_amount=amount, month=month, year=year
    ))
    try:
        db.session.commit()
        flash("Budget saved successfully.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("A budget already exists for this category and month.", "error")
    return redirect(url_for("budget.get_budgets"))


# update_budget
@budget_bp.post("/<int:budget_id>/update")
@login_required
def update_budget(budget_id):
    budget = Budget.query.filter_by(
        budget_id=budget_id, user_id=g.user.user_id
    ).first_or_404()
    values = read_budget_form()
    if not values:
        flash("Enter valid budget details. Amount must be greater than zero.", "error")
        return redirect(url_for("budget.get_budgets"))

    category_id, amount, month, year = values
    duplicate = Budget.query.filter(
        Budget.user_id == g.user.user_id,
        Budget.category_id == category_id,
        Budget.month == month,
        Budget.year == year,
        Budget.budget_id != budget_id
    ).first()
    if duplicate:
        flash("A budget already exists for this category and month.", "error")
    else:
        budget.category_id = category_id
        budget.budget_amount = amount
        budget.month = month
        budget.year = year
        db.session.commit()
        flash("Budget updated successfully.", "success")
    return redirect(url_for("budget.get_budgets"))