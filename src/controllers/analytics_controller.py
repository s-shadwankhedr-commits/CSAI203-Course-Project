from flask import Blueprint, Response, abort, g, render_template, request

from src.services import analytics_service, budget_service, expense_service, export_service
from src.utils.decorators import login_required

# Blueprint
analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")


# Routes
# dashboard (FR-19, FR-24)
@analytics_bp.get("/")
@login_required
def dashboard():
    month, year = analytics_service.parse_month_year(
        request.args.get("month"), request.args.get("year")
    )
    user_id = g.user.user_id
    return render_template(
        "analytics/analytics.html",
        month=month, year=year,
        month_names=analytics_service.MONTH_NAMES,
        summary=analytics_service.monthly_summary(user_id, month, year),
        breakdown=analytics_service.category_breakdown(user_id, month, year),
        trend=analytics_service.monthly_trend(user_id, month, year),
        comparison=analytics_service.month_comparison(user_id, month, year),
        alerts=budget_service.alerts_for_month(user_id, month, year),
    )


# export (FR-20): the format is chosen by an adapter
def export_response(extension):
    adapter = export_service.get_adapter(extension)
    if adapter is None:
        abort(404)
    _filters, expenses = expense_service.search_expenses(g.user.user_id, request.args)
    rows = export_service.to_rows(g.user.user_id, expenses)
    return Response(
        adapter.render(rows),
        mimetype=adapter.mimetype,
        headers={"Content-Disposition": f"attachment; filename={adapter.filename()}"},
    )


# export_csv (FR-20)
@analytics_bp.get("/export.csv")
@login_required
def export_csv():
    return export_response("csv")


# export_json (Adapter: same rows, different format)
@analytics_bp.get("/export.json")
@login_required
def export_json():
    return export_response("json")
