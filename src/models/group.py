from datetime import datetime

from src.extensions import db


# Group model (FR-10)
class Group(db.Model):
    __tablename__ = "Groups"

    group_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    group_name = db.Column(db.String(100), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    owner = db.relationship("User", lazy="joined")
    memberships = db.relationship(
        "GroupMembership", back_populates="group",
        cascade="all, delete-orphan", lazy="select"
    )

    # repr
    def __repr__(self):
        return f"<Group {self.group_id}: {self.group_name}>"
