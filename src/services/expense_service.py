"""Reading the History / export filters (shared by both pages)."""
from src.repositories.expense_repository import expense_repository, parse_amount, parse_date

FILTER_NAMES = ("start_date", "end_date", "category_id", "min_amount", "max_amount", "q")
MAX_KEYWORD_LENGTH = 100


# read_filters
def read_filters(args):
    """Returns (echo, expenses_kwargs). Invalid values are dropped and also
    cleared in the echo, so the form shows only what was applied."""
    echo = {name: (args.get(name, "") or "").strip() for name in FILTER_NAMES}
    start, end = parse_date(echo["start_date"]), parse_date(echo["end_date"])
    low, high = parse_amount(echo["min_amount"]), parse_amount(echo["max_amount"])
    if start is None:
        echo["start_date"] = ""
    if end is None:
        echo["end_date"] = ""
    if low is None:
        echo["min_amount"] = ""
    if high is None:
        echo["max_amount"] = ""
    echo["q"] = echo["q"][:MAX_KEYWORD_LENGTH]
    category_id = int(echo["category_id"]) if echo["category_id"].isdigit() else None
    return echo, {"start": start, "end": end, "category_id": category_id,
                  "low": low, "high": high, "keyword": echo["q"] or None}


# search_expenses (FR-8, FR-21)
def search_expenses(user_id, args):
    echo, kwargs = read_filters(args)
    return echo, expense_repository.search(user_id, **kwargs)
