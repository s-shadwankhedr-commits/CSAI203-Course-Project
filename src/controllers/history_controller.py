from flask import Blueprint, render_template, request, g
from src.repositories.category_repository import category_repository
from src.services import expense_service
from src.utils.decorators import login_required

# Blueprint
history_bp = Blueprint("history", __name__, url_prefix="/history")


# Routes
# get_expense_history (FR-8, FR-21)
@history_bp.get("/")
@login_required
def get_expense_history():
    filters, expenses = expense_service.search_expenses(g.user.user_id, request.args)
    categories = category_repository.available_to(g.user.user_id)
    return render_template("expenses/history.html", expenses=expenses,
                           categories=categories, filters=filters)
