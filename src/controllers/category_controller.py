from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from src.extensions import db
from src.models.category import Category
from src.models.expense import Expense
from src.utils.decorators import login_required

# Blueprint
category_bp = Blueprint("category", __name__, url_prefix="/categories")


# Routes
# get_categories
@category_bp.get("/")
@login_required
def get_categories():
    user_id = g.user.user_id
    categories = Category.query.filter(
        (Category.user_id == user_id) | (Category.isDefault.is_(True))
    ).order_by(Category.isDefault.desc(), Category.category_name).all()
    return render_template("categories/categories.html", categories=categories)


# add_category
@category_bp.post("/add")
@login_required
def add_category():
    name = request.form.get("category_name", "").strip()
    if not name:
        flash("Please enter a category name.", "error")
        return redirect(url_for("category.get_categories"))

    category = Category(category_name=name, isDefault=False, user_id=g.user.user_id)
    db.session.add(category)
    db.session.commit()
    flash("Category added successfully.", "success")
    return redirect(url_for("category.get_categories"))


# update_category
@category_bp.post("/<int:category_id>/update")
@login_required
def update_category(category_id):
    category = Category.query.filter_by(
        category_id=category_id, user_id=g.user.user_id, isDefault=False
    ).first_or_404()

    name = request.form.get("category_name", "").strip()
    if not name:
        flash("Please enter a category name.", "error")
    else:
        category.category_name = name
        db.session.commit()
        flash("Category updated successfully.", "success")
    return redirect(url_for("category.get_categories"))


# delete_category
@category_bp.post("/<int:category_id>/delete")
@login_required
def delete_category(category_id):
    category = Category.query.filter_by(
        category_id=category_id, user_id=g.user.user_id, isDefault=False
    ).first_or_404()

    linked_expense = Expense.query.filter_by(category_id=category_id).first()
    if linked_expense:
        flash("Reassign expenses in this category before deleting it.", "error")
    else:
        db.session.delete(category)
        db.session.commit()
        flash("Category deleted successfully.", "success")
    return redirect(url_for("category.get_categories"))