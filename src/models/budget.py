from src.extensions import db
from sqlalchemy import UniqueConstraint


# Budget model
class Budget(db.Model):
    __tablename__ = "Budgets"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "category_id", "month", "year",
            name="unique_user_category_month_year"
        ),
    )

    budget_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=False)
    category_id = db.Column(
        db.Integer, db.ForeignKey("Categories.category_id"), nullable=False
    )
    budget_amount = db.Column(db.Numeric(10, 2), nullable=False)
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
