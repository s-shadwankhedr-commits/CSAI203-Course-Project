from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from src.repositories.category_repository import category_repository
from src.utils.decorators import login_required

# Blueprint
category_bp = Blueprint("category", __name__, url_prefix="/categories")


# Routes
# get_categories
@category_bp.get("/")
@login_required
def get_categories():
    user_id = g.user.user_id
    categories = category_repository.available_to(user_id, default_first=True)
    return render_template("categories/categories.html", categories=categories)


# add_category
@category_bp.post("/add")
@login_required
def add_category():
    name = request.form.get("category_name", "").strip()
    if not name:
        flash("Please enter a category name.", "error")
        return redirect(url_for("category.get_categories"))

    category_repository.create(name, g.user.user_id)
    flash("Category added successfully.", "success")
    return redirect(url_for("category.get_categories"))


# update_category
@category_bp.post("/<int:category_id>/update")
@login_required
def update_category(category_id):
    category = category_repository.get_owned_or_404(category_id, g.user.user_id)

    name = request.form.get("category_name", "").strip()
    if not name:
        flash("Please enter a category name.", "error")
    else:
        category_repository.rename(category, name)
        flash("Category updated successfully.", "success")
    return redirect(url_for("category.get_categories"))


# delete_category
@category_bp.post("/<int:category_id>/delete")
@login_required
def delete_category(category_id):
    category = category_repository.get_owned_or_404(category_id, g.user.user_id)

    if category_repository.has_expenses(category_id):
        flash("Reassign expenses in this category before deleting it.", "error")
    else:
        category_repository.remove(category)
        flash("Category deleted successfully.", "success")
    return redirect(url_for("category.get_categories"))