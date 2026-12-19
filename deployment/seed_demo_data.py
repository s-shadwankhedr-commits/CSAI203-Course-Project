"""Fill the database with SAMPLE data so the app can be demonstrated quickly.

All names, e-mails and amounts below are invented demo data.
Demo accounts (password for all of them: demo12345):
    demo.alice@example.com, demo.bob@example.com, demo.carol@example.com

Usage (from the project root):
    python deployment/seed_demo_data.py
In Docker:
    docker exec -it <container> python deployment/seed_demo_data.py   (copy the file in first)
It is safe to run twice: nothing happens if the demo users already exist.
"""
import os
import sys
from datetime import date, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app  # noqa: E402
from src.extensions import db  # noqa: E402
from src.models.budget import Budget  # noqa: E402
from src.models.category import Category  # noqa: E402
from src.models.expense import Expense  # noqa: E402
from src.models.user import User  # noqa: E402
from src.services import group_service, split_service  # noqa: E402

PASSWORD = "demo12345"


def main():
    app = create_app()
    with app.app_context():
        if User.query.filter_by(email="demo.alice@example.com").first():
            print("Demo data already exists - nothing to do.")
            return
        users = {}
        for name, email in [("Demo Alice", "demo.alice@example.com"),
                            ("Demo Bob", "demo.bob@example.com"),
                            ("Demo Carol", "demo.carol@example.com")]:
            user = User(full_name=name, email=email)
            user.set_password(PASSWORD)
            db.session.add(user)
            users[name.split()[1]] = user
        db.session.commit()

        category = {c.category_name: c.category_id for c in Category.query.filter_by(isDefault=True)}
        today = date.today()
        alice = users["Alice"]
        sample = [("Lunch", "Food", 85), ("Metro card", "Transport", 120), ("Groceries", "Food", 640),
                  ("Phone bill", "Bills", 199), ("Cinema", "Entertainment", 150), ("Jacket", "Shopping", 900)]
        for index, (description, cat, amount) in enumerate(sample):
            db.session.add(Expense(user_id=alice.user_id, category_id=category[cat], description=description,
                                   amount=Decimal(amount), expense_date=today - timedelta(days=index * 3)))
        db.session.add(Budget(user_id=alice.user_id, category_id=category["Food"],
                              budget_amount=Decimal("800"), month=today.month, year=today.year))
        db.session.commit()

        group = group_service.create_group("Demo Apartment", alice.user_id)
        for other in (users["Bob"], users["Carol"]):
            group_service.add_member(group, other)
        ids = [u.user_id for u in users.values()]
        group_service.create_shared_expense(
            group.group_id, alice.user_id, "Groceries", Decimal("600.00"), today, "Equal",
            split_service.equal_split(Decimal("600.00"), ids))
        group_service.create_shared_expense(
            group.group_id, users["Bob"].user_id, "Internet", Decimal("500.00"), today, "Custom",
            split_service.custom_split(Decimal("500.00"), {ids[0]: "200", ids[1]: "300"}))
        group_service.create_settlement(group.group_id, users["Carol"].user_id, alice.user_id,
                                        Decimal("100.00"), today)
        print("Demo data created. Log in as demo.alice@example.com / demo12345")


if __name__ == "__main__":
    main()
