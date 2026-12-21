import re

from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash, g)

from src.repositories.user_repository import user_repository

# Blueprint and constants
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


# FR-01: registration
# register
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("analytics.dashboard"))

    if request.method == "GET":
        return render_template("auth/register.html", form={})

    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    errors = []
    if not full_name or not email or not password:
        errors.append("Name, email and password are all required.")
    else:
        if not EMAIL_PATTERN.match(email):
            errors.append("Please enter a valid email address.")
        if len(password) < MIN_PASSWORD_LENGTH:
            errors.append(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
        if user_repository.get_by_email(email):
            errors.append("This email is already registered.")

    if errors:
        for message in errors:
            flash(message, "error")
        # send back what they typed, except the password
        return render_template("auth/register.html",
                               form={"full_name": full_name, "email": email}), 400

    user_repository.create(full_name, email, password)

    flash("Account created! You can log in now.", "success")
    return redirect(url_for("auth.login"))


# FR-02: login
# login
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("analytics.dashboard"))

    if request.method == "GET":
        return render_template("auth/login.html", form={})

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    user = user_repository.get_by_email(email)

    # same message for "no such email" and "wrong password" on purpose
    if user is None or not user.check_password(password):
        flash("Incorrect email or password.", "error")
        return render_template("auth/login.html", form={"email": email}), 401

    session.clear()
    session["user_id"] = user.user_id
    return redirect(url_for("analytics.dashboard"))


# FR-03: logout
# logout
@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))