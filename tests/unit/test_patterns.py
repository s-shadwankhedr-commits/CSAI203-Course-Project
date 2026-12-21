"""Bonus 1D: Strategy (split types) and Adapter (export formats)."""
from decimal import Decimal

from conftest import add_expense
from src.services import export_service, split_service


def D(text):
    return Decimal(text)


# ---- Strategy pattern ----
def test_strategy_selects_split_by_name_and_rejects_unknown():
    assert isinstance(split_service.get_strategy("Equal"), split_service.EqualSplitStrategy)
    assert split_service.get_strategy("Equal").split(D("10.00"), {1: "", 2: "", 3: ""}) == {
        1: D("3.34"), 2: D("3.33"), 3: D("3.33")}
    try:
        split_service.get_strategy("Percent")
    except split_service.SplitError:
        return
    raise AssertionError("unknown split type must be rejected")


# ---- Adapter pattern ----
def test_adapters_render_same_rows_as_csv_and_json():
    rows = [{"date": "2026-11-01", "category": "Food", "description": "=SUM(A1)", "amount": "9.50"}]
    csv_text = export_service.get_adapter("csv").render(rows)
    assert "'=SUM(A1)" in csv_text and csv_text.startswith("Date,Category")
    assert '"description": "=SUM(A1)"' in export_service.get_adapter("json").render(rows)
    assert export_service.get_adapter("xml") is None


def test_json_export_route(alice, cat):
    add_expense(alice, 12, cat("Food"), description="tea")
    response = alice.get("/analytics/export.json")
    assert response.mimetype == "application/json"
    assert response.get_json()["expenses"][0]["description"] == "tea"
