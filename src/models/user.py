from datetime import datetime

from werkzeug.security import generate_password_hash, check_password_hash

from src.extensions import db


# User model
class User(db.Model):
    __tablename__ = "Users"

    user_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)  # stores the hash, never the real password
    currency = db.Column(db.String(10), nullable=False, default="EGP")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    # set_password
    def set_password(self, raw_password):
        self.password = generate_password_hash(raw_password)

    # check_password
    def check_password(self, raw_password):
        return check_password_hash(self.password, raw_password)

    # repr
    def __repr__(self):
        return f"<User {self.email}>"