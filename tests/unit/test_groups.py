"""FR-10 to FR-16: groups, members, shared expenses, balances, settlements."""
from decimal import Decimal

from src.models.expense_share import ExpenseShare
from src.models.group import Group
from src.models.group_membership import GroupMembership
from src.models.settlement import Settlement
from src.models.shared_expense import SharedExpense
from src.services.group_service import compute_balances
from conftest import user_id


def make_group(app, owner, members=("bob@example.com",)):
    owner.post("/groups/create", data={"group_name": "Apartment A"})
    with app.app_context():
        group_id = Group.query.one().group_id
    for email in members:
        owner.post(f"/groups/{group_id}/members/add", data={"email": email})
    return group_id


def add_bill(client, group_id, payer, participants, amount="600", split="Equal", extra=None):
    data = {"description": "groceries", "amount": amount, "expense_date": "2026-11-10",
            "payer_id": str(payer), "split_type": split,
            "participants": [str(p) for p in participants]}
    data.update(extra or {})
    return client.post(f"/groups/{group_id}/expenses/add", data=data)


def balances(app, group_id):
    with app.app_context():
        return compute_balances(group_id)


def test_fr10_creator_becomes_owner_and_admin(app, alice):
    group_id = make_group(app, alice, members=())
    with app.app_context():
        group = Group.query.one()
        membership = GroupMembership.query.filter_by(group_id=group_id).one()
        assert group.owner_id == user_id(app, "alice@example.com")
        assert membership.role == "Admin"


def test_fr11_add_members_blocks_duplicates_and_non_owner(app, alice, bob, carol):
    group_id = make_group(app, alice, members=("bob@example.com", "bob@example.com"))
    with app.app_context():
        assert GroupMembership.query.filter_by(group_id=group_id).count() == 2
    assert bob.post(f"/groups/{group_id}/members/add",
                    data={"email": "carol@example.com"}).status_code == 403


def test_fr11_cannot_remove_member_with_outstanding_balance(app, alice, bob):
    group_id = make_group(app, alice)
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="300")
    alice.post(f"/groups/{group_id}/members/{b}/remove")
    with app.app_context():
        assert GroupMembership.query.filter_by(group_id=group_id, user_id=b).count() == 1


def test_fr11_can_remove_member_with_zero_balance(app, alice, bob):
    group_id = make_group(app, alice)
    b = user_id(app, "bob@example.com")
    alice.post(f"/groups/{group_id}/members/{b}/remove")
    with app.app_context():
        assert GroupMembership.query.filter_by(group_id=group_id, user_id=b).count() == 0


def test_fr12_fr13_equal_bill_saved_with_three_equal_shares(app, alice, bob, carol):
    group_id = make_group(app, alice, members=("bob@example.com", "carol@example.com"))
    ids = [user_id(app, e) for e in ("alice@example.com", "bob@example.com", "carol@example.com")]
    add_bill(alice, group_id, payer=ids[0], participants=ids, amount="600")
    with app.app_context():
        assert SharedExpense.query.count() == 1
        assert sorted(Decimal(s.share_amount) for s in ExpenseShare.query.all()) == [Decimal("200.00")] * 3


def test_fr12_payer_or_participant_outside_group_rejected(app, alice, bob, carol):
    group_id = make_group(app, alice)                       # carol is NOT a member
    a, c = user_id(app, "alice@example.com"), user_id(app, "carol@example.com")
    add_bill(alice, group_id, payer=c, participants=[a])
    add_bill(alice, group_id, payer=a, participants=[a, c])
    with app.app_context():
        assert SharedExpense.query.count() == 0


def test_fr14_custom_split_saved_and_mismatch_rejected(app, alice, bob):
    group_id = make_group(app, alice)
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="500", split="Custom",
             extra={f"share_{a}": "200", f"share_{b}": "300"})
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="500", split="Custom",
             extra={f"share_{a}": "200", f"share_{b}": "250"})
    with app.app_context():
        assert SharedExpense.query.count() == 1
        assert sorted(Decimal(s.share_amount) for s in ExpenseShare.query.all()) == [Decimal("200.00"), Decimal("300.00")]


def test_fr15_balances_positive_for_payer_negative_for_debtor(app, alice, bob):
    group_id = make_group(app, alice)
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="300")
    result = balances(app, group_id)
    assert result[a] == Decimal("150.00") and result[b] == Decimal("-150.00")


def test_fr16_settlement_cannot_exceed_debt_and_clears_balance(app, alice, bob):
    group_id = make_group(app, alice)
    a, b = user_id(app, "alice@example.com"), user_id(app, "bob@example.com")
    add_bill(alice, group_id, payer=a, participants=[a, b], amount="300")
    pay = lambda amount: bob.post(f"/groups/{group_id}/settlements/add", data={
        "payer_id": str(b), "receiver_id": str(a), "amount": amount, "settlement_date": "2026-11-12"})
    pay("200")                                              # more than the 150 owed -> rejected
    with app.app_context():
        assert Settlement.query.count() == 0
    pay("150")
    result = balances(app, group_id)
    assert result[a] == Decimal("0.00") and result[b] == Decimal("0.00")


def test_group_pages_are_hidden_from_non_members(app, alice, carol):
    group_id = make_group(app, alice, members=())
    assert carol.get(f"/groups/{group_id}").status_code == 404
