from datetime import datetime

from src.extensions import db

SPLIT_EQUAL = "Equal"
SPLIT_CUSTOM = "Custom"


# SharedExpense model (FR-12)
class SharedExpense(db.Model):
    __tablename__ = "SharedExpenses"

    shared_expense_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    group_id = db.Column(db.Integer, db.ForeignKey("Groups.group_id"), nullable=False)
    paid_by_user_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    expense_date = db.Column(db.Date, nullable=False)
    split_type = db.Column(db.String(10), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    payer = db.relationship("User", lazy="joined")
    shares = db.relationship(
        "ExpenseShare", back_populates="shared_expense",
        cascade="all, delete-orphan", lazy="select"
    )

    # repr
    def __repr__(self):
        return f"<SharedExpense {self.shared_expense_id}: {self.total_amount}>"
