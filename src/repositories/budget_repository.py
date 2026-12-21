from src.extensions import db
from src.models.budget import Budget
from src.repositories.base import BaseRepository


class BudgetRepository(BaseRepository):
    def for_user(self, user_id):
        return Budget.query.filter_by(user_id=user_id).order_by(
            Budget.year.desc(), Budget.month.desc()).all()

    def for_month(self, user_id, month, year):
        return Budget.query.filter_by(user_id=user_id, month=month, year=year).all()

    def get_for_user_or_404(self, budget_id, user_id):
        return Budget.query.filter_by(budget_id=budget_id, user_id=user_id).first_or_404()

    def find(self, user_id, category_id, month, year):
        return Budget.query.filter_by(
            user_id=user_id, category_id=category_id, month=month, year=year).first()

    def find_duplicate(self, user_id, category_id, month, year, except_id):
        return Budget.query.filter(
            Budget.user_id == user_id, Budget.category_id == category_id,
            Budget.month == month, Budget.year == year,
            Budget.budget_id != except_id).first()

    def create(self, user_id, category_id, amount, month, year):
        """Returns False if the database's unique rule rejects it (a race)."""
        from sqlalchemy.exc import IntegrityError
        self.add(Budget(user_id=user_id, category_id=category_id,
                        budget_amount=amount, month=month, year=year))
        try:
            self.commit()
            return True
        except IntegrityError:
            self.rollback()
            return False

    def update(self, budget, category_id, amount, month, year):
        budget.category_id = category_id
        budget.budget_amount = amount
        budget.month = month
        budget.year = year
        self.commit()


budget_repository = BudgetRepository()
