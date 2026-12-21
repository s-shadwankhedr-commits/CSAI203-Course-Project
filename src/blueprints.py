"""Blueprint registry (Bonus 1A): one list of every feature module of the app.

Each blueprint is a self-contained feature (routes + url_prefix). Adding a
feature means adding one line here; create_app() does not change.
"""
from src.controllers.analytics_controller import analytics_bp
from src.controllers.auth_controller import auth_bp
from src.controllers.budget_controller import budget_bp
from src.controllers.category_controller import category_bp
from src.controllers.expense_controller import expense_bp
from src.controllers.group_controller import group_bp
from src.controllers.history_controller import history_bp
from src.controllers.user_controller import user_bp

BLUEPRINTS = (auth_bp, user_bp, expense_bp, category_bp, budget_bp, history_bp,
              group_bp, analytics_bp)


def register_blueprints(app):
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)
