"""FR-19 analytics and FR-20 CSV export."""
import csv
import io

from conftest import add_expense


def test_fr19_summary_and_category_percentages(alice, cat):
    add_expense(alice, 400, cat("Food"), "2026-11-03")
    add_expense(alice, 600, cat("Rent"), "2026-11-04")
    add_expense(alice, 999, cat("Food"), "2026-10-04")       # other month, must not count
    page = alice.get("/analytics/?month=11&year=2026").get_data(as_text=True)
    assert "1000.00" in page          # total for November
    assert "40.0%" in page and "60.0%" in page


def test_fr19_month_selection_changes_the_report(alice, cat):
    add_expense(alice, 123, cat("Food"), "2026-09-03")
    assert "123.00" in alice.get("/analytics/?month=9&year=2026").get_data(as_text=True)
    assert "123.00" not in alice.get("/analytics/?month=8&year=2026").get_data(as_text=True)


def read_csv(response):
    return list(csv.reader(io.StringIO(response.get_data(as_text=True))))


def test_fr20_csv_contains_only_filtered_rows_with_required_columns(alice, cat):
    add_expense(alice, 50, cat("Food"), "2026-10-05", "october lunch")
    add_expense(alice, 70, cat("Food"), "2026-11-05", "november lunch")
    response = alice.get("/analytics/export.csv?start_date=2026-10-01&end_date=2026-10-31")
    assert response.mimetype == "text/csv"
    rows = read_csv(response)
    assert rows[0] == ["Date", "Category", "Description", "Amount"]
    assert rows[1:] == [["2026-10-05", "Food", "october lunch", "50.00"]]


def test_fr20_csv_never_includes_another_users_expenses(alice, bob, cat):
    add_expense(alice, 50, cat("Food"), "2026-10-05", "alice only")
    rows = read_csv(bob.get("/analytics/export.csv"))
    assert rows == [["Date", "Category", "Description", "Amount"]]


def test_fr20_csv_neutralises_spreadsheet_formulas(alice, cat):
    add_expense(alice, 5, cat("Food"), "2026-10-05", "=HYPERLINK(\"http://x\")")
    rows = read_csv(alice.get("/analytics/export.csv"))
    assert rows[1][2].startswith("'=")
