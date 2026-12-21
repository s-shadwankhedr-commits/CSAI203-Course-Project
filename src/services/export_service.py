"""Exporting expenses in different file formats.

Adapter pattern (Bonus 1D): the rest of the app produces one neutral list of
rows (date, category, description, amount). Each adapter converts that list to
the format an outside tool expects (CSV for spreadsheets, JSON for programs).
Adding a format means adding an adapter class and one registry entry.
"""
import csv
import io
import json
from abc import ABC, abstractmethod

from src.repositories.category_repository import category_repository

CSV_HEADER = ["Date", "Category", "Description", "Amount"]
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


# safe_cell
def safe_cell(text):
    """Stop spreadsheet programs from running a cell as a formula."""
    text = str(text)
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


# to_rows
def to_rows(user_id, expenses):
    names = {c.category_id: c.category_name for c in category_repository.available_to(user_id)}
    return [{
        "date": e.expense_date.isoformat(),
        "category": names.get(e.category_id, ""),
        "description": e.description,
        "amount": f"{e.amount:.2f}",
    } for e in expenses]


class ExportAdapter(ABC):
    extension = ""
    mimetype = ""

    @abstractmethod
    def render(self, rows):
        """rows: list of dicts with date, category, description, amount."""

    def filename(self):
        return f"expense_report.{self.extension}"


class CsvExportAdapter(ExportAdapter):
    extension = "csv"
    mimetype = "text/csv"

    def render(self, rows):
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(CSV_HEADER)
        for row in rows:
            writer.writerow([row["date"], safe_cell(row["category"]),
                             safe_cell(row["description"]), row["amount"]])
        return buffer.getvalue()


class JsonExportAdapter(ExportAdapter):
    extension = "json"
    mimetype = "application/json"

    def render(self, rows):
        return json.dumps({"expenses": rows}, indent=2)


ADAPTERS = {adapter.extension: adapter for adapter in (CsvExportAdapter(), JsonExportAdapter())}


# get_adapter
def get_adapter(extension):
    return ADAPTERS.get(extension)
