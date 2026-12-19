import os

from flask import Flask, g, session, redirect, url_for

from src.extensions import db
from src.models.user import User
from src.models.category import Category
from src.models.expense import Expense
from src.models.budget import Budget
from src.models.group import Group
from src.models.group_membership import GroupMembership
from src.models.shared_expense import SharedExpense
from src.models.expense_share import ExpenseShare
from src.models.settlement import Settlement
from src.controllers.auth_controller import auth_bp
from src.controllers.user_controller import user_bp
from src.controllers.expense_controller import expense_bp
from src.controllers.category_controller import category_bp
from src.controllers.budget_controller import budget_bp
from src.controllers.history_controller import history_bp
from src.controllers.group_controller import group_bp
from src.controllers.analytics_controller import analytics_bp

DEFAULT_CATEGORIES = ["Food", "Transport", "Rent", "Bills", "Shopping", "Health", "Entertainment", "Other"]


# App factory
# create_app
def create_app(test_config=None):
    app = Flask(__name__, template_folder="src/views", static_folder="src/static")
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///expenses.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    if test_config:
        app.config.update(test_config)

    # In production the secret key must come from the environment (never the default)
    if os.environ.get("APP_ENV") == "production" and app.config["SECRET_KEY"] == "dev-secret-change-me":
        raise RuntimeError("SECRET_KEY must be set when APP_ENV=production (see .env.example).")

    db.init_app(app)

    for bp in (auth_bp, user_bp, expense_bp, category_bp, budget_bp, history_bp,
               group_bp, analytics_bp):
        app.register_blueprint(bp)

    # load_current_user
    @app.before_request
    def load_current_user():
        user_id = session.get("user_id")

        if user_id:
            g.user = db.session.get(User, user_id)
        else:
            g.user = None

    # index
    @app.route("/")
    def index():
        if g.user:
            return redirect(url_for("analytics.dashboard"))
        else:
            return redirect(url_for("auth.login"))

    # health (used by Docker and CI to check the app is up)
    @app.route("/health")
    def health():
        return {"status": "ok"}

    with app.app_context():
        db.create_all()
        create_indexes()
        seed_default_categories()
        db.engine.dispose()  # no open connection is shared with gunicorn worker processes

    return app


# Indexes for the queries behind the dashboard, history and group balances.
# CREATE INDEX IF NOT EXISTS is safe to repeat and also works on older database files.
INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS ix_expenses_user_date ON Expenses (user_id, expense_date)",
    "CREATE INDEX IF NOT EXISTS ix_shared_expenses_group ON SharedExpenses (group_id)",
    "CREATE INDEX IF NOT EXISTS ix_expense_shares_expense ON ExpenseShares (shared_expense_id)",
    "CREATE INDEX IF NOT EXISTS ix_settlements_group ON Settlements (group_id)",
]


# create_indexes
def create_indexes():
    from sqlalchemy import text
    for statement in INDEX_STATEMENTS:
        db.session.execute(text(statement))
    db.session.commit()


# Seed data
# seed_default_categories
def seed_default_categories():
    if Category.query.filter_by(isDefault=True).first() is None:
        for name in DEFAULT_CATEGORIES:
            db.session.add(Category(category_name=name, isDefault=True, user_id=None))
        db.session.commit()


# Run
if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
