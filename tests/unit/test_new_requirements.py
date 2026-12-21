"""Bonus 2: the five new requirements FR-21 .. FR-25."""
from decimal import Decimal

from conftest import add_expense, user_id
from src.models.shared_expense import SharedExpense
from src.models.group_membership import GroupMembership
from src.services import analytics_service
from src.services.group_service import suggest_settlements
from test_groups import add_bill, make_group


def D(text):
    return Decimal(text)


# ---- FR-21: keyword search in expense history ----
def test_fr21_search_matches_description_case_insensitively(alice, cat):
    add_expense(alice, 50, cat("Food"), description="Pizza night")
    add_expense(alice, 20, cat("Food"), description="Bus ticket")
    page = alice.get("/history/?q=PIZZA").get_data(as_text=True)
    assert "Pizza night" in page and "Bus ticket" not in page


def test_fr21_search_treats_percent_as_plain_text_and_combines_with_filters(alice, cat):
    add_expense(alice, 50, cat("Food"), description="100% juice")
    add_expense(alice, 80, cat("Food"), description="juice bar")
    page = alice.get("/history/?q=%25&min_amount=10").get_data(as_text=True)
    assert "100% juice" in page and "juice bar" not in page


def test_fr21_search_only_sees_own_expenses(alice, bob, cat):
    add_expense(alice, 50, cat("Food"), description="secret lunch")
    assert "secret lunch" not in bob.get("/history/?q=secret").get_data(as_text=True)


# ---- FR-22: delete a shared expense ----
def test_fr22_payer_deletes_bill_and_balances_return_to_zero(app, alice, bob):
    group_id = make_group(app, alice)
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="300")
    with app.app_context():
        expense_id = SharedExpense.query.one().shared_expense_id
    response = alice.post(f"/groups/{group_id}/expenses/{expense_id}/delete", follow_redirects=True)
    assert "Balances were recalculated" in response.get_data(as_text=True)
    with app.app_context():
        assert SharedExpense.query.count() == 0
        from src.models.expense_share import ExpenseShare
        from src.services.group_service import compute_balances
        assert ExpenseShare.query.count() == 0
        assert set(compute_balances(group_id).values()) == {D("0.00")}


def test_fr22_only_payer_or_owner_may_delete(app, alice, bob, carol):
    group_id = make_group(app, alice, members=("bob@example.com", "carol@example.com"))
    a, b, c = (user_id(app, e) for e in ("alice@example.com", "bob@example.com", "carol@example.com"))
    add_bill(bob, group_id, payer=b, participants=[a, b, c], amount="300")
    with app.app_context():
        expense_id = SharedExpense.query.one().shared_expense_id
    carol.post(f"/groups/{group_id}/expenses/{expense_id}/delete")
    with app.app_context():
        assert SharedExpense.query.count() == 1          # carol is neither payer nor owner
    alice.post(f"/groups/{group_id}/expenses/{expense_id}/delete")
    with app.app_context():
        assert SharedExpense.query.count() == 0          # the owner may


# ---- FR-23: leave a group ----
def test_fr23_member_with_zero_balance_can_leave(app, alice, bob):
    group_id = make_group(app, alice)
    b = user_id(app, "bob@example.com")
    response = bob.post(f"/groups/{group_id}/leave", follow_redirects=True)
    assert "You left the group" in response.get_data(as_text=True)
    with app.app_context():
        assert GroupMembership.query.filter_by(group_id=group_id, user_id=b).count() == 0


def test_fr23_cannot_leave_with_balance_and_owner_cannot_leave(app, alice, bob):
    group_id = make_group(app, alice)
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="300")
    assert "Settle your balance" in bob.post(f"/groups/{group_id}/leave", follow_redirects=True).get_data(as_text=True)
    assert "owner cannot leave" in alice.post(f"/groups/{group_id}/leave", follow_redirects=True).get_data(as_text=True)
    with app.app_context():
        assert GroupMembership.query.filter_by(group_id=group_id).count() == 2


# ---- FR-24: month-over-month comparison ----
def test_fr24_comparison_with_previous_month(app, alice, cat):
    add_expense(alice, 100, cat("Food"), date="2026-10-05")
    add_expense(alice, 150, cat("Food"), date="2026-11-05")
    add_expense(alice, 40, cat("Transport"), date="2026-11-06")
    with app.app_context():
        result = analytics_service.month_comparison(user_id(app, "alice@example.com"), 11, 2026)
    assert result["previous"] == D("100.00") and result["current"] == D("190.00")
    assert result["change"] == D("90.00") and result["percent"] == D("90.0")
    assert result["previous_label"] == "Oct 2026"
    food = next(r for r in result["categories"] if r["name"] == "Food")
    assert food["change"] == D("50.00")


def test_fr24_comparison_handles_january_and_zero_previous(app, alice, cat):
    add_expense(alice, 70, cat("Food"), date="2026-01-10")
    with app.app_context():
        result = analytics_service.month_comparison(user_id(app, "alice@example.com"), 1, 2026)
    assert result["previous_label"] == "Dec 2025"
    assert result["percent"] is None
    assert "no spending in the previous month" in alice.get("/analytics/?month=1&year=2026").get_data(as_text=True)


# ---- FR-25: settlement suggestions ----
def test_fr25_suggestions_clear_every_balance_with_few_transfers():
    balances = {1: D("-50.00"), 2: D("-30.00"), 3: D("80.00"), 4: D("0.00")}
    transfers = suggest_settlements(balances)
    assert transfers == [(1, 3, D("50.00")), (2, 3, D("30.00"))]
    net = dict(balances)
    for payer, receiver, amount in transfers:
        net[payer] += amount
        net[receiver] -= amount
    assert all(value == 0 for value in net.values())


def test_fr25_suggestions_empty_when_settled_and_shown_on_page(app, alice, bob):
    assert suggest_settlements({1: D("0.00"), 2: D("0.00")}) == []
    group_id = make_group(app, alice)
    assert "Everyone is settled up" in alice.get(f"/groups/{group_id}").get_data(as_text=True)
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="300")
    assert "Bob pays Alice 150.00" in alice.get(f"/groups/{group_id}").get_data(as_text=True)
