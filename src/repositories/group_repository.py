from sqlalchemy import func
from sqlalchemy.orm import selectinload

from src.extensions import db
from src.models.expense_share import ExpenseShare
from src.models.group import Group
from src.models.group_membership import GroupMembership, ROLE_ADMIN, ROLE_MEMBER
from src.models.settlement import Settlement, STATUS_RECORDED
from src.models.shared_expense import SharedExpense
from src.repositories.base import BaseRepository


class GroupRepository(BaseRepository):
    # groups and members
    def get(self, group_id):
        return db.session.get(Group, group_id)

    def for_member(self, user_id):
        return (Group.query.join(GroupMembership, GroupMembership.group_id == Group.group_id)
                .filter(GroupMembership.user_id == user_id)
                .order_by(Group.group_name).all())

    def create(self, name, owner_id):
        group = Group(group_name=name, owner_id=owner_id)
        group.memberships.append(GroupMembership(user_id=owner_id, role=ROLE_ADMIN))
        self.add(group)
        self.commit()
        return group

    def membership(self, group_id, user_id):
        return GroupMembership.query.filter_by(group_id=group_id, user_id=user_id).first()

    def memberships(self, group_id):
        return GroupMembership.query.filter_by(group_id=group_id).order_by(
            GroupMembership.membership_id).all()

    def member_ids(self, group_id):
        return {row.user_id for row in self.memberships(group_id)}

    def add_member(self, group_id, user_id):
        self.add(GroupMembership(group_id=group_id, user_id=user_id, role=ROLE_MEMBER))
        self.commit()

    def remove_member(self, membership):
        self.delete(membership)
        self.commit()

    # shared expenses
    def shared_expenses(self, group_id):
        return (SharedExpense.query.options(selectinload(SharedExpense.shares))
                .filter_by(group_id=group_id)
                .order_by(SharedExpense.expense_date.desc(),
                          SharedExpense.shared_expense_id.desc()).all())

    def get_shared_expense(self, group_id, shared_expense_id):
        return SharedExpense.query.filter_by(
            group_id=group_id, shared_expense_id=shared_expense_id).first()

    def add_shared_expense(self, group_id, payer_id, description, total, expense_date,
                           split_type, shares):
        """Stages the bill and its shares in the session. The caller commits."""
        expense = SharedExpense(group_id=group_id, paid_by_user_id=payer_id,
                                description=description, total_amount=total,
                                expense_date=expense_date, split_type=split_type)
        self.add(expense)
        self.flush()
        for user_id, amount in sorted(shares.items()):
            self.add(ExpenseShare(shared_expense_id=expense.shared_expense_id,
                                  user_id=user_id, share_amount=amount,
                                  is_paid=(user_id == payer_id)))
        return expense

    # settlements
    def settlements(self, group_id):
        return Settlement.query.filter_by(group_id=group_id).order_by(
            Settlement.settlement_date.desc(), Settlement.settlement_id.desc()).all()

    def add_settlement(self, group_id, payer_id, receiver_id, amount, settlement_date):
        settlement = Settlement(group_id=group_id, payer_user_id=payer_id,
                                receiver_user_id=receiver_id, amount=amount,
                                settlement_date=settlement_date, status=STATUS_RECORDED)
        self.add(settlement)
        return settlement

    # totals used for balances (FR-15): each returns [(user_id, total)]
    def paid_totals(self, group_id):
        return db.session.query(
            SharedExpense.paid_by_user_id, func.sum(SharedExpense.total_amount)
        ).filter(SharedExpense.group_id == group_id).group_by(
            SharedExpense.paid_by_user_id).all()

    def share_totals(self, group_id):
        return db.session.query(
            ExpenseShare.user_id, func.sum(ExpenseShare.share_amount)
        ).join(SharedExpense, SharedExpense.shared_expense_id == ExpenseShare.shared_expense_id
        ).filter(SharedExpense.group_id == group_id).group_by(ExpenseShare.user_id).all()

    def settlement_sent_totals(self, group_id):
        return db.session.query(Settlement.payer_user_id, func.sum(Settlement.amount)).filter(
            Settlement.group_id == group_id).group_by(Settlement.payer_user_id).all()

    def settlement_received_totals(self, group_id):
        return db.session.query(Settlement.receiver_user_id, func.sum(Settlement.amount)).filter(
            Settlement.group_id == group_id).group_by(Settlement.receiver_user_id).all()


group_repository = GroupRepository()
