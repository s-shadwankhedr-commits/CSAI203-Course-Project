from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import func

from src.extensions import db
from src.models.expense import Expense
from src.repositories.base import BaseRepository


def escape_like(text):
    """Make % and _ in a search word match themselves."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def parse_date(text):
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def parse_amount(text):
    try:
        value = Decimal(text) if text else None
    except InvalidOperation:
        return None
    return value if value is not None and value.is_finite() else None


class ExpenseRepository(BaseRepository):
    def get_for_user(self, expense_id, user_id):
        return Expense.query.filter_by(expense_id=expense_id, user_id=user_id).first()

    def create(self, user_id, category_id, description, amount, expense_date):
        expense = Expense(user_id=user_id, category_id=category_id, description=description,
                          amount=amount, expense_date=expense_date)
        self.add(expense)
        self.commit()
        return expense

    def update(self, expense, category_id, description, amount, expense_date):
        expense.description = description
        expense.amount = amount
        expense.category_id = category_id
        expense.expense_date = expense_date
        self.commit()

    def remove(self, expense):
        self.delete(expense)
        self.commit()

    def paginate_for_user(self, user_id, page, per_page):
        return (Expense.query.filter_by(user_id=user_id)
                .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
                .paginate(page=page, per_page=per_page, error_out=False))

    def search(self, user_id, start=None, end=None, category_id=None,
               low=None, high=None, keyword=None):
        """Filtered list used by History and by the exports (FR-8, FR-20, FR-21)."""
        query = Expense.query.filter_by(user_id=user_id)
        if start:
            query = query.filter(Expense.expense_date >= start)
        if end:
            query = query.filter(Expense.expense_date <= end)
        if category_id is not None:
            query = query.filter(Expense.category_id == category_id)
        if low is not None:
            query = query.filter(Expense.amount >= low)
        if high is not None:
            query = query.filter(Expense.amount <= high)
        if keyword:
            pattern = f"%{escape_like(keyword.lower())}%"
            query = query.filter(func.lower(Expense.description).like(pattern, escape="\\"))
        return query.order_by(Expense.expense_date.desc(), Expense.expense_id.desc()).all()

    def total_and_count(self, user_id, start, end, category_id=None):
        query = db.session.query(
            func.coalesce(func.sum(Expense.amount), 0), func.count(Expense.expense_id)
        ).filter(Expense.user_id == user_id, Expense.expense_date >= start,
                 Expense.expense_date < end)
        if category_id is not None:
            query = query.filter(Expense.category_id == category_id)
        return query.one()

    def totals_by_category(self, user_id, start, end):
        """[(category_id, category_name, total)] for the period."""
        from src.models.category import Category
        return db.session.query(
            Category.category_id, Category.category_name, func.sum(Expense.amount)
        ).join(Category, Category.category_id == Expense.category_id).filter(
            Expense.user_id == user_id, Expense.expense_date >= start,
            Expense.expense_date < end
        ).group_by(Category.category_id, Category.category_name).all()


expense_repository = ExpenseRepository()
