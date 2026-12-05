from src.extensions import db


# Category model
class Category(db.Model):
    __tablename__ = "Categories"

    category_id = db.Column(db.Integer, primary_key=True)
    category_name = db.Column(db.String(80), nullable=False)
    isDefault = db.Column(db.Boolean, default=False, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=True)
