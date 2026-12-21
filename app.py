import os

from flask import Flask, g, session, redirect, url_for

from config import CONFIGS, resolve_config_name
from src.blueprints import register_blueprints
from src.extensions import db
from src.models.category import Category
from src.models.user import User

# importing the models registers their tables with SQLAlchemy
from src.models import (budget, category, expense, expense_share, group,  # noqa: F401
                        group_membership, settlement, shared_expense, user)

DEFAULT_CATEGORIES = ["Food", "Transport", "Rent", "Bills", "Shopping", "Health", "Entertainment", "Other"]


# App factory (Bonus 1B)
# create_app
def create_app(config_name=None, overrides=None):
    """Build the app for one configuration: "development", "testing" or "production".

    With no name, APP_ENV decides (default: development). For backward
    compatibility a dict given as the first argument is treated as overrides.
    """
    if isinstance(config_name, dict):
        config_name, overrides = None, config_name

    config_class = CONFIGS[resolve_config_name(config_name)]
    app = Flask(__name__, template_folder="src/views", static_folder="src/static")
    app.config.from_object(config_class)
    app.config.update(config_class.from_environment())
    if overrides:
        app.config.update(overrides)
    config_class.validate(app.config)

    db.init_app(app)
    register_blueprints(app)

    # load_current_user
    @app.before_request
    def load_current_user():
        user_id = session.get("user_id")
        g.user = db.session.get(User, user_id) if user_id else None

    # index
    @app.route("/")
    def index():
        if g.user:
            return redirect(url_for("analytics.dashboard"))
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
