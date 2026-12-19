from src.extensions import db


# ExpenseShare model (FR-13, FR-14)
class ExpenseShare(db.Model):
    __tablename__ = "ExpenseShares"

    share_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    shared_expense_id = db.Column(
        db.Integer, db.ForeignKey("SharedExpenses.shared_expense_id"), nullable=False
    )
    user_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=False)
    share_amount = db.Column(db.Numeric(10, 2), nullable=False)
    is_paid = db.Column(db.Boolean, nullable=False, default=False)

    shared_expense = db.relationship("SharedExpense", back_populates="shares")
    user = db.relationship("User", lazy="joined")

    # repr
    def __repr__(self):
        return f"<ExpenseShare user={self.user_id} amount={self.share_amount}>"
