"""NFR-04: a shared bill and all its shares are saved as one complete operation.
The database failure is simulated 20 times (10 at commit time, 10 while a share is
being written, after the bill row was already flushed)."""
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import OperationalError

from src.extensions import db
from src.models.expense_share import ExpenseShare
from src.models.shared_expense import SharedExpense
from src.services import group_service
from conftest import user_id
from test_groups import make_group

RUNS = 10


def counts():
    return SharedExpense.query.count(), ExpenseShare.query.count()


@pytest.fixture()
def group_setup(app, alice, bob):
    group_id = make_group(app, alice)
    return group_id, user_id(app, "alice@example.com"), user_id(app, "bob@example.com")


def save_bill(group_id, a, b):
    return group_service.create_shared_expense(
        group_id, a, "bill", Decimal("300.00"), date(2026, 11, 10), "Equal",
        {a: Decimal("150.00"), b: Decimal("150.00")})


def test_nfr04_failure_at_commit_leaves_nothing_saved(app, group_setup, monkeypatch):
    group_id, a, b = group_setup
    with app.app_context():
        monkeypatch.setattr(db.session, "commit", lambda: (_ for _ in ()).throw(OperationalError("x", {}, Exception("disk error"))))
        for _ in range(RUNS):
            with pytest.raises(OperationalError):
                save_bill(group_id, a, b)
            assert counts() == (0, 0)
        monkeypatch.undo()
        assert group_service.compute_balances(group_id) == {a: Decimal("0.00"), b: Decimal("0.00")}


def test_nfr04_failure_while_writing_a_share_leaves_nothing_saved(app, group_setup, monkeypatch):
    group_id, a, b = group_setup
    real_flush = db.session.flush
    calls = {"n": 0}

    def flaky_flush(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] % 2 == 0:     # first flush (the bill row) works, the second one fails
            raise OperationalError("x", {}, Exception("disk error"))
        return real_flush(*args, **kwargs)

    with app.app_context():
        for _ in range(RUNS):
            monkeypatch.setattr(db.session, "flush", flaky_flush)
            monkeypatch.setattr(db.session, "commit", lambda: flaky_flush())
            with pytest.raises(OperationalError):
                save_bill(group_id, a, b)
            monkeypatch.undo()
            assert counts() == (0, 0)
        # and a normal save still works afterwards
        save_bill(group_id, a, b)
        assert counts() == (1, 2)
        assert group_service.compute_balances(group_id)[a] == Decimal("150.00")
