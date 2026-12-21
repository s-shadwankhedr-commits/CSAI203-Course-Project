from flask import Blueprint, render_template, request, redirect, url_for, flash, g

from src.repositories.user_repository import user_repository
from src.utils.decorators import login_required

# Blueprint and constants
user_bp = Blueprint("user", __name__, url_prefix="/profile")

MIN_PASSWORD_LENGTH = 8
CURRENCIES = ["EGP", "USD", "EUR", "GBP", "SAR", "AED"]


# FR-04: profile management
# get_profile
@user_bp.route("/", methods=["GET"])
@login_required
def get_profile():
    return render_template("profile/profile.html", user=g.user, currencies=CURRENCIES)


# update_profile
@user_bp.route("/update", methods=["POST"])
@login_required
def update_profile():
    new_name = request.form.get("full_name", "").strip()

    if not new_name:
        flash("Name cannot be empty.", "error")
    elif len(new_name) > 100:
        flash("Name is too long (100 characters max).", "error")
    else:
        g.user.full_name = new_name
        user_repository.commit()
        flash("Profile updated.", "success")

    return redirect(url_for("user.get_profile"))


# change_password
@user_bp.route("/password", methods=["POST"])
@login_required
def change_password():
    current = request.form.get("current_password", "")
    new = request.form.get("new_password", "")
    confirm = request.form.get("confirm_password", "")

    if not g.user.check_password(current):
        flash("Current password is incorrect.", "error")
    elif len(new) < MIN_PASSWORD_LENGTH:
        flash(f"New password must be at least {MIN_PASSWORD_LENGTH} characters.", "error")
    elif new != confirm:
        flash("New password and confirmation do not match.", "error")
    else:
        g.user.set_password(new)
        user_repository.commit()
        flash("Password changed.", "success")

    return redirect(url_for("user.get_profile"))


# update_currency
@user_bp.route("/currency", methods=["POST"])
@login_required
def update_currency():
    currency = request.form.get("currency", "")

    if currency not in CURRENCIES:
        flash("Please choose a currency from the list.", "error")
    else:
        g.user.currency = currency
        user_repository.commit()
        flash("Preferred currency updated.", "success")

    return redirect(url_for("user.get_profile"))