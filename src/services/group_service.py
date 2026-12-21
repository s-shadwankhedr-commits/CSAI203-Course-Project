from decimal import Decimal

from sqlalchemy.exc import SQLAlchemyError

from src.repositories.group_repository import group_repository as repo

ZERO = Decimal("0.00")


class GroupError(ValueError):
    """Raised when a group operation breaks a business rule."""


# member_ids
def member_ids(group_id):
    return repo.member_ids(group_id)


# money_sum
def money_sum(value):
    return Decimal(str(value or 0)).quantize(ZERO)


# compute_balances (FR-15)
def compute_balances(group_id):
    """Net balance per member. Positive = the group owes the member,
    negative = the member owes the group. Uses SQL totals, so it stays fast
    even when a group has many bills."""
    balances = {user_id: ZERO for user_id in member_ids(group_id)}
    adjustments = (
        (repo.paid_totals(group_id), 1),
        (repo.share_totals(group_id), -1),
        (repo.settlement_sent_totals(group_id), 1),
        (repo.settlement_received_totals(group_id), -1),
    )
    for rows, sign in adjustments:
        for user_id, total in rows:
            balances[user_id] = balances.get(user_id, ZERO) + sign * money_sum(total)
    return balances


# suggest_settlements (FR-25)
def suggest_settlements(balances):
    """Fewest transfers that clear every balance. Greedy: the biggest debtor
    pays the biggest creditor until someone reaches zero. Returns a list of
    (payer_id, receiver_id, amount)."""
    debtors = sorted(((-b, uid) for uid, b in balances.items() if b < 0), key=lambda x: (-x[0], x[1]))
    creditors = sorted(((b, uid) for uid, b in balances.items() if b > 0), key=lambda x: (-x[0], x[1]))
    debtors = [list(item) for item in debtors]
    creditors = [list(item) for item in creditors]
    transfers = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        amount = min(debtors[i][0], creditors[j][0])
        transfers.append((debtors[i][1], creditors[j][1], amount))
        debtors[i][0] -= amount
        creditors[j][0] -= amount
        if debtors[i][0] == ZERO:
            i += 1
        if creditors[j][0] == ZERO:
            j += 1
    return transfers


# create_group (FR-10)
def create_group(name, owner_id):
    return repo.create(name, owner_id)


# add_member (FR-11)
def add_member(group, user):
    if repo.membership(group.group_id, user.user_id):
        raise GroupError("This user is already a member of the group.")
    repo.add_member(group.group_id, user.user_id)


# remove_member (FR-11)
def remove_member(group, user_id):
    if user_id == group.owner_id:
        raise GroupError("The group owner cannot be removed.")
    membership = repo.membership(group.group_id, user_id)
    if membership is None:
        raise GroupError("This user is not a member of the group.")
    if compute_balances(group.group_id).get(user_id, ZERO) != ZERO:
        raise GroupError("This member still has an outstanding balance and cannot be removed.")
    repo.remove_member(membership)


# leave_group (FR-23)
def leave_group(group, user_id):
    """A member leaves by themselves. The owner cannot (they would orphan the
    group), and nobody can leave while they owe or are owed money."""
    if user_id == group.owner_id:
        raise GroupError("The group owner cannot leave the group.")
    membership = repo.membership(group.group_id, user_id)
    if membership is None:
        raise GroupError("You are not a member of this group.")
    if compute_balances(group.group_id).get(user_id, ZERO) != ZERO:
        raise GroupError("Settle your balance before leaving the group.")
    repo.remove_member(membership)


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
        expense = repo.add_shared_expense(group_id, payer_id, description, total,
                                          expense_date, split_type, shares)
        repo.commit()
    except SQLAlchemyError:
        repo.rollback()
        raise
    return expense


# delete_shared_expense (FR-22)
def delete_shared_expense(group, shared_expense_id, acting_user_id):
    """Only the person who paid the bill or the group owner may delete it.
    The shares go with it, so balances are recalculated automatically."""
    expense = repo.get_shared_expense(group.group_id, shared_expense_id)
    if expense is None:
        raise GroupError("Shared expense not found.")
    if acting_user_id not in (expense.paid_by_user_id, group.owner_id):
        raise GroupError("Only the payer or the group owner can delete this expense.")
    try:
        repo.delete(expense)
        repo.commit()
    except SQLAlchemyError:
        repo.rollback()
        raise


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
        settlement = repo.add_settlement(group_id, payer_id, receiver_id, amount, settlement_date)
        repo.commit()
    except SQLAlchemyError:
        repo.rollback()
        raise
    return settlement
