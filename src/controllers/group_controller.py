from datetime import date

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)
from sqlalchemy.exc import SQLAlchemyError

from src.repositories.group_repository import group_repository
from src.repositories.user_repository import user_repository
from src.services import group_service, split_service
from src.services.split_service import SPLIT_EQUAL
from src.services.money import to_money
from src.utils.decorators import login_required

# Blueprint
group_bp = Blueprint("group", __name__, url_prefix="/groups")


# Helper functions
# load_group
def load_group(group_id):
    """Return the group if the logged-in user belongs to it. Non-members get 404,
    so the existence of other people's groups is not revealed."""
    group = group_repository.get(group_id)
    if group is None:
        abort(404)
    if group_repository.membership(group_id, g.user.user_id) is None:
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
    groups = group_repository.for_member(g.user.user_id)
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
    memberships = group_repository.memberships(group_id)
    expenses = group_repository.shared_expenses(group_id)
    settlements = group_repository.settlements(group_id)
    names = {m.user_id: m.user.full_name for m in memberships}
    suggestions = [(names[p], names[r], amount) for p, r, amount
                   in group_service.suggest_settlements(balances) if p in names and r in names]
    return render_template(
        "groups/group_detail.html", group=group, memberships=memberships,
        balances=balances, expenses=expenses, settlements=settlements, suggestions=suggestions,
        is_owner=(group.owner_id == g.user.user_id), today=date.today().isoformat(),
    )


# add_member (FR-11)
@group_bp.post("/<int:group_id>/members/add")
@login_required
def add_member(group_id):
    group = load_group(group_id)
    require_owner(group)
    email = request.form.get("email", "").strip().lower()
    user = user_repository.get_by_email(email) if email else None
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
    elif split_type not in split_service.STRATEGIES:
        flash("Choose a valid split type.", "error")
    else:
        try:
            strategy = split_service.get_strategy(split_type)
            raw = {uid: request.form.get(f"share_{uid}", "") for uid in participants}
            shares = strategy.split(total, raw)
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



# delete_shared_expense (FR-22)
@group_bp.post("/<int:group_id>/expenses/<int:shared_expense_id>/delete")
@login_required
def delete_shared_expense(group_id, shared_expense_id):
    group = load_group(group_id)
    try:
        group_service.delete_shared_expense(group, shared_expense_id, g.user.user_id)
        flash("Shared expense deleted. Balances were recalculated.", "success")
    except group_service.GroupError as error:
        flash(str(error), "error")
    except SQLAlchemyError:
        flash("The expense could not be deleted, so nothing was changed.", "error")
    return back_to_group(group_id)


# leave_group (FR-23)
@group_bp.post("/<int:group_id>/leave")
@login_required
def leave_group(group_id):
    group = load_group(group_id)
    try:
        group_service.leave_group(group, g.user.user_id)
    except group_service.GroupError as error:
        flash(str(error), "error")
        return back_to_group(group_id)
    flash("You left the group.", "success")
    return redirect(url_for("group.list_groups"))
