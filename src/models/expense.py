from datetime import datetime

from src.extensions import db


# Expense model
class Expense(db.Model):
    __tablename__ = "Expenses"

    expense_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("Users.user_id"),
        nullable=False
    )
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("Categories.category_id"),
        nullable=False
    )
    description = db.Column(db.String(250), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    expense_date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    # used by the history page to show the category name
    category = db.relationship("Category", lazy="joined")

    # repr
    def __repr__(self):
        return f"<Expense {self.expense_id}: {self.amount}>"
