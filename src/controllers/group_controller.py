from datetime import date

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload

from src.extensions import db
from src.models.group import Group
from src.models.group_membership import GroupMembership
from src.models.settlement import Settlement
from src.models.shared_expense import SharedExpense, SPLIT_CUSTOM, SPLIT_EQUAL
from src.models.user import User
from src.services import group_service, split_service
from src.services.money import to_money
from src.utils.decorators import login_required

# Blueprint
group_bp = Blueprint("group", __name__, url_prefix="/groups")


# Helper functions
# load_group
def load_group(group_id):
    """Return the group if the logged-in user belongs to it. Non-members get 404,
    so the existence of other people's groups is not revealed."""
    group = db.session.get(Group, group_id)
    if group is None:
        abort(404)
    is_member = GroupMembership.query.filter_by(
        group_id=group_id, user_id=g.user.user_id).first()
    if is_member is None:
        abort(404)
    return group


# require_owner
def require_owner(group):
    if group.owner_id != g.user.user_id:
        abort(403)


# back_to_group
def back_to_group(group_id):
    return redirect(url_for("group.group_detail", group_id=group_id))


# Routes
# list_groups
@group_bp.get("/")
@login_required
def list_groups():
    groups = (
        Group.query.join(GroupMembership, GroupMembership.group_id == Group.group_id)
        .filter(GroupMembership.user_id == g.user.user_id)
        .order_by(Group.group_name).all()
    )
    return render_template("groups/groups.html", groups=groups)


# create_group (FR-10)
@group_bp.post("/create")
@login_required
def create_group():
    name = request.form.get("group_name", "").strip()
    if not name:
        flash("Please enter a group name.", "error")
    elif len(name) > 100:
        flash("Group name must be 100 characters or less.", "error")
    else:
        group = group_service.create_group(name, g.user.user_id)
        flash("Group created. You are the group owner.", "success")
        return back_to_group(group.group_id)
    return redirect(url_for("group.list_groups"))


# group_detail
@group_bp.get("/<int:group_id>")
@login_required
def group_detail(group_id):
    group = load_group(group_id)
    balances = group_service.compute_balances(group_id)
    memberships = GroupMembership.query.filter_by(group_id=group_id).order_by(
        GroupMembership.membership_id).all()
    expenses = SharedExpense.query.options(selectinload(SharedExpense.shares)).filter_by(
        group_id=group_id).order_by(
        SharedExpense.expense_date.desc(), SharedExpense.shared_expense_id.desc()).all()
    settlements = Settlement.query.filter_by(group_id=group_id).order_by(
        Settlement.settlement_date.desc(), Settlement.settlement_id.desc()).all()
    return render_template(
        "groups/group_detail.html", group=group, memberships=memberships,
        balances=balances, expenses=expenses, settlements=settlements,
        is_owner=(group.owner_id == g.user.user_id), today=date.today().isoformat(),
    )


# add_member (FR-11)
@group_bp.post("/<int:group_id>/members/add")
@login_required
def add_member(group_id):
    group = load_group(group_id)
    require_owner(group)
    email = request.form.get("email", "").strip().lower()
    user = User.query.filter_by(email=email).first() if email else None
    if user is None:
        flash("No registered user has that email address.", "error")
    else:
        try:
            group_service.add_member(group, user)
            flash(f"{user.full_name} was added to the group.", "success")
        except group_service.GroupError as error:
            flash(str(error), "error")
    return back_to_group(group_id)


# remove_member (FR-11)
@group_bp.post("/<int:group_id>/members/<int:user_id>/remove")
@login_required
def remove_member(group_id, user_id):
    group = load_group(group_id)
    require_owner(group)
    try:
        group_service.remove_member(group, user_id)
        flash("Member removed.", "success")
    except group_service.GroupError as error:
        flash(str(error), "error")
    return back_to_group(group_id)


# read_participants
def read_participants(group_id):
    ids = set()
    for text in request.form.getlist("participants"):
        if not text.isdigit():
            return None
        ids.add(int(text))
    return ids


# add_shared_expense (FR-12, FR-13, FR-14)
@group_bp.post("/<int:group_id>/expenses/add")
@login_required
def add_shared_expense(group_id):
    load_group(group_id)

    description = request.form.get("description", "").strip()
    total = to_money(request.form.get("amount", ""))
    split_type = request.form.get("split_type", SPLIT_EQUAL)
    payer_text = request.form.get("payer_id", "")
    participants = read_participants(group_id)

    try:
        expense_date = date.fromisoformat(request.form.get("expense_date", ""))
    except ValueError:
        expense_date = None

    if not description or len(description) > 255:
        flash("Enter a description (up to 255 characters).", "error")
    elif total is None or total <= 0:
        flash("The amount must be greater than zero.", "error")
    elif expense_date is None:
        flash("Enter a valid date.", "error")
    elif not payer_text.isdigit() or participants is None:
        flash("Choose a valid payer and participants.", "error")
    elif split_type not in (SPLIT_EQUAL, SPLIT_CUSTOM):
        flash("Choose a valid split type.", "error")
    else:
        try:
            if split_type == SPLIT_EQUAL:
                shares = split_service.equal_split(total, participants)
            else:
                raw = {uid: request.form.get(f"share_{uid}", "") for uid in participants}
                shares = split_service.custom_split(total, raw)
            group_service.create_shared_expense(
                group_id, int(payer_text), description, total,
                expense_date, split_type, shares)
            flash("Shared expense saved.", "success")
        except (split_service.SplitError, group_service.GroupError) as error:
            flash(str(error), "error")
        except SQLAlchemyError:
            flash("The bill could not be saved, so nothing was changed. Please try again.", "error")
    return back_to_group(group_id)


# add_settlement (FR-16)
@group_bp.post("/<int:group_id>/settlements/add")
@login_required
def add_settlement(group_id):
    load_group(group_id)

    amount = to_money(request.form.get("amount", ""))
    payer_text = request.form.get("payer_id", "")
    receiver_text = request.form.get("receiver_id", "")
    try:
        settlement_date = date.fromisoformat(request.form.get("settlement_date", ""))
    except ValueError:
        settlement_date = None

    if amount is None or amount <= 0:
        flash("The settlement amount must be greater than zero.", "error")
    elif settlement_date is None:
        flash("Enter a valid date.", "error")
    elif not payer_text.isdigit() or not receiver_text.isdigit():
        flash("Choose a valid payer and recipient.", "error")
    else:
        try:
            group_service.create_settlement(
                group_id, int(payer_text), int(receiver_text), amount, settlement_date)
            flash("Settlement recorded.", "success")
        except group_service.GroupError as error:
            flash(str(error), "error")
        except SQLAlchemyError:
            flash("The settlement could not be saved. Please try again.", "error")
    return back_to_group(group_id)
