from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from src.extensions import db
from src.models.expense_share import ExpenseShare
from src.models.group import Group
from src.models.group_membership import GroupMembership, ROLE_ADMIN, ROLE_MEMBER
from src.models.settlement import Settlement, STATUS_RECORDED
from src.models.shared_expense import SharedExpense

ZERO = Decimal("0.00")


class GroupError(ValueError):
    """Raised when a group operation breaks a business rule."""


# member_ids
def member_ids(group_id):
    rows = GroupMembership.query.filter_by(group_id=group_id).all()
    return {row.user_id for row in rows}


# money_sum
def money_sum(value):
    return Decimal(str(value or 0)).quantize(ZERO)


# compute_balances (FR-15)
def compute_balances(group_id):
    """Net balance per member. Positive = the group owes the member,
    negative = the member owes the group. Uses SQL totals, so it stays fast
    even when a group has many bills."""
    balances = {user_id: ZERO for user_id in member_ids(group_id)}

    paid = db.session.query(
        SharedExpense.paid_by_user_id, func.sum(SharedExpense.total_amount)
    ).filter(SharedExpense.group_id == group_id).group_by(SharedExpense.paid_by_user_id).all()
    for user_id, total in paid:
        balances[user_id] = balances.get(user_id, ZERO) + money_sum(total)

    owed = db.session.query(
        ExpenseShare.user_id, func.sum(ExpenseShare.share_amount)
    ).join(SharedExpense, SharedExpense.shared_expense_id == ExpenseShare.shared_expense_id
    ).filter(SharedExpense.group_id == group_id).group_by(ExpenseShare.user_id).all()
    for user_id, total in owed:
        balances[user_id] = balances.get(user_id, ZERO) - money_sum(total)

    sent = db.session.query(Settlement.payer_user_id, func.sum(Settlement.amount)).filter(
        Settlement.group_id == group_id).group_by(Settlement.payer_user_id).all()
    for user_id, total in sent:
        balances[user_id] = balances.get(user_id, ZERO) + money_sum(total)

    received = db.session.query(Settlement.receiver_user_id, func.sum(Settlement.amount)).filter(
        Settlement.group_id == group_id).group_by(Settlement.receiver_user_id).all()
    for user_id, total in received:
        balances[user_id] = balances.get(user_id, ZERO) - money_sum(total)

    return balances


# create_group (FR-10)
def create_group(name, owner_id):
    group = Group(group_name=name, owner_id=owner_id)
    group.memberships.append(GroupMembership(user_id=owner_id, role=ROLE_ADMIN))
    db.session.add(group)
    db.session.commit()
    return group


# add_member (FR-11)
def add_member(group, user):
    if GroupMembership.query.filter_by(group_id=group.group_id, user_id=user.user_id).first():
        raise GroupError("This user is already a member of the group.")
    db.session.add(GroupMembership(group_id=group.group_id, user_id=user.user_id, role=ROLE_MEMBER))
    db.session.commit()


# remove_member (FR-11)
def remove_member(group, user_id):
    if user_id == group.owner_id:
        raise GroupError("The group owner cannot be removed.")
    membership = GroupMembership.query.filter_by(group_id=group.group_id, user_id=user_id).first()
    if membership is None:
        raise GroupError("This user is not a member of the group.")
    balance = compute_balances(group.group_id).get(user_id, ZERO)
    if balance != ZERO:
        raise GroupError("This member still has an outstanding balance and cannot be removed.")
    db.session.delete(membership)
    db.session.commit()


# create_shared_expense (FR-12, NFR-04)
def create_shared_expense(group_id, payer_id, description, total, expense_date,
                          split_type, shares):
    """Save the bill and all its shares as ONE transaction. If anything fails,
    nothing is saved (NFR-04)."""
    members = member_ids(group_id)
    if payer_id not in members:
        raise GroupError("The payer must be a member of the group.")
    if not shares or any(user_id not in members for user_id in shares):
        raise GroupError("All participants must be members of the group.")
    if sum(shares.values()) != total:
        raise GroupError("The shares do not add up to the total.")

    try:
        expense = SharedExpense(
            group_id=group_id, paid_by_user_id=payer_id, description=description,
            total_amount=total, expense_date=expense_date, split_type=split_type
        )
        db.session.add(expense)
        db.session.flush()  # get the id, but nothing is committed yet
        for user_id, amount in sorted(shares.items()):
            db.session.add(ExpenseShare(
                shared_expense_id=expense.shared_expense_id,
                user_id=user_id, share_amount=amount,
                is_paid=(user_id == payer_id)
            ))
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise
    return expense


# create_settlement (FR-16)
def create_settlement(group_id, payer_id, receiver_id, amount, settlement_date):
    members = member_ids(group_id)
    if payer_id not in members or receiver_id not in members:
        raise GroupError("Payer and recipient must both be members of the group.")
    if payer_id == receiver_id:
        raise GroupError("Payer and recipient must be different members.")
    if amount <= 0:
        raise GroupError("The settlement amount must be greater than zero.")

    balance = compute_balances(group_id).get(payer_id, ZERO)
    debt = -balance if balance < 0 else ZERO
    if amount > debt:
        raise GroupError(f"The amount exceeds the payer's outstanding debt ({debt}).")

    try:
        settlement = Settlement(
            group_id=group_id, payer_user_id=payer_id, receiver_user_id=receiver_id,
            amount=amount, settlement_date=settlement_date, status=STATUS_RECORDED
        )
        db.session.add(settlement)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise
    return settlement
